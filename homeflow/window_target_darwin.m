//go:build darwin && cgo

#import <AppKit/AppKit.h>
#import <ApplicationServices/ApplicationServices.h>
#import <Foundation/Foundation.h>
#include <string.h>
#include <stdint.h>
#include "window_restore_policy.h"
#include "window_geometry_policy.h"
#import <CoreGraphics/CoreGraphics.h>
#import <dispatch/dispatch.h>

extern int HomeFlowWindowCancelled(uintptr_t handle);

static NSString *HFWindowName(NSString *value) {
    if (!value) return @"";
    NSString *s = [[value lowercaseString] stringByReplacingOccurrencesOfString:@"ё" withString:@"е"];
    NSArray *parts = [s componentsSeparatedByCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
    NSMutableArray *nonempty = [NSMutableArray array];
    for (NSString *part in parts) if (part.length) [nonempty addObject:part];
    return [nonempty componentsJoinedByString:@" "];
}

static BOOL HFWindowMatches(NSRunningApplication *app, NSSet *names) {
    if (!app || app.terminated || !app.finishedLaunching ||
        app.activationPolicy != NSApplicationActivationPolicyRegular ||
        app.processIdentifier == NSRunningApplication.currentApplication.processIdentifier) return NO;
    return [names containsObject:HFWindowName(app.localizedName)] ||
           [names containsObject:HFWindowName(app.bundleIdentifier)] ||
           [names containsObject:HFWindowName(app.bundleURL.lastPathComponent.stringByDeletingPathExtension)];
}

static BOOL HFWindowHasPID(AXUIElementRef window, pid_t pid) {
    pid_t actual = 0;
    return window && CFGetTypeID(window) == AXUIElementGetTypeID() &&
           AXUIElementGetPid(window, &actual) == kAXErrorSuccess && actual == pid;
}

// -1 is unknown, 0 is false, 1 is true for the requested AX attribute.
static int HFWindowBoolean(AXUIElementRef window, CFStringRef attribute) {
    CFTypeRef value = NULL;
    AXError err = AXUIElementCopyAttributeValue(window, attribute, &value);
    int result = -1;
    if (err == kAXErrorSuccess && value == kCFBooleanTrue) result = 1;
    else if (err == kAXErrorSuccess && value == kCFBooleanFalse) result = 0;
    if (value) CFRelease(value);
    return result;
}

// The returned AX element is borrowed from the retained list. The caller
// releases *list on every exit, including partial enumeration or cancellation.
static int HFReadRestoreWindow(AXUIElementRef ax, pid_t pid, uintptr_t handle,
                              CFTypeRef *list, AXUIElementRef *selected, int *state) {
    if (HomeFlowWindowCancelled(handle)) return 8;
    AXError err = AXUIElementCopyAttributeValue(ax, kAXWindowsAttribute, list);
    if (err == kAXErrorAPIDisabled) return 1;
    if (err != kAXErrorSuccess || !*list || CFGetTypeID(*list) != CFArrayGetTypeID()) return 6;
    CFIndex count = CFArrayGetCount((CFArrayRef)*list);
    if (count < 0 || count > HF_RESTORE_MAX_WINDOWS) return 6;
    int states[HF_RESTORE_MAX_WINDOWS];
    for (CFIndex i = 0; i < count; ++i) {
        if (HomeFlowWindowCancelled(handle)) return 8;
        AXUIElementRef candidate = (AXUIElementRef)CFArrayGetValueAtIndex((CFArrayRef)*list, i);
        if (!candidate || CFGetTypeID(candidate) != AXUIElementGetTypeID()) return 6;
        AXUIElementSetMessagingTimeout(candidate, 1.0f);
        if (!HFWindowHasPID(candidate, pid)) return 6;
        states[i] = HFWindowBoolean(candidate, kAXMinimizedAttribute);
        if (states[i] < 0) return 6;
    }
    if (HomeFlowWindowCancelled(handle)) return 8;
    size_t index = 0;
    int result = HFRestoreSelection(states, (size_t)count, &index);
    if (result == 0) {
        *selected = (AXUIElementRef)CFArrayGetValueAtIndex((CFArrayRef)*list, (CFIndex)index);
        *state = states[index];
    }
    return result;
}

// Read only AX geometry. Unsupported or malformed data is not a frame.
static BOOL HFReadWindowFrame(AXUIElementRef window, HFWindowRect *out) {
    CFTypeRef position = NULL, size = NULL;
    CGPoint p = CGPointZero;
    CGSize z = CGSizeZero;
    BOOL valid = AXUIElementCopyAttributeValue(window, kAXPositionAttribute, &position) == kAXErrorSuccess &&
        position && CFGetTypeID(position) == AXValueGetTypeID() &&
        AXValueGetValue((AXValueRef)position, kAXValueCGPointType, &p) &&
        AXUIElementCopyAttributeValue(window, kAXSizeAttribute, &size) == kAXErrorSuccess &&
        size && CFGetTypeID(size) == AXValueGetTypeID() &&
        AXValueGetValue((AXValueRef)size, kAXValueCGSizeType, &z);
    if (position) CFRelease(position);
    if (size) CFRelease(size);
    HFWindowRect frame = {p.x, p.y, z.width, z.height};
    if (!valid || !HFWindowRectValid(frame)) return NO;
    *out = frame;
    return YES;
}

static BOOL HFFrameNear(HFWindowRect a, HFWindowRect b, double tolerance) {
    return fabs(a.x-b.x) <= tolerance && fabs(a.y-b.y) <= tolerance &&
           fabs(a.width-b.width) <= tolerance && fabs(a.height-b.height) <= tolerance;
}

typedef struct {
    HFWindowRect area;
    CGDirectDisplayID display;
    BOOL valid;
} HFWindowScreen;

// AppKit's primary screen defines the vertical conversion to AX's
// top-left origin. Cross-check full screen bounds against CoreGraphics.
// A window spanning displays is deliberately not relocated on a guess.
static HFWindowScreen HFWindowScreenOnMain(HFWindowRect frame) {
    HFWindowScreen result = {0};
    @autoreleasepool {
        NSArray<NSScreen *> *screens = NSScreen.screens;
        if (screens.count == 0 || screens.count > 16) return result;
        NSScreen *primary = screens.firstObject;
        NSNumber *primaryID = primary.deviceDescription[@"NSScreenNumber"];
        if (!primaryID || primaryID.unsignedIntValue != CGMainDisplayID()) return result;
        double top = NSMaxY(primary.frame);
        CGRect window = CGRectMake(frame.x, frame.y, frame.width, frame.height);
        for (NSScreen *screen in screens) {
            NSNumber *number = screen.deviceDescription[@"NSScreenNumber"];
            if (!number) return (HFWindowScreen){0};
            CGDirectDisplayID display = number.unsignedIntValue;
            NSRect full = screen.frame, visible = screen.visibleFrame;
            HFWindowRect fullAX = {NSMinX(full), top-NSMaxY(full), full.size.width, full.size.height};
            HFWindowRect area = {NSMinX(visible), top-NSMaxY(visible), visible.size.width, visible.size.height};
            CGRect bounds = CGDisplayBounds(display);
            HFWindowRect cg = {bounds.origin.x, bounds.origin.y, bounds.size.width, bounds.size.height};
            if (!HFWindowRectValid(fullAX) || !HFWindowRectValid(area) ||
                !HFWindowRectValid(cg) || !HFFrameNear(fullAX, cg, 0.5) ||
                !CGRectContainsRect(bounds, CGRectMake(area.x, area.y, area.width, area.height)))
                return (HFWindowScreen){0};
            if (!CGRectContainsRect(bounds, window)) continue;
            if (result.valid) return (HFWindowScreen){0};
            result = (HFWindowScreen){area, display, YES};
        }
    }
    return result;
}

static HFWindowScreen HFWindowScreenSnapshot(HFWindowRect frame) {
    if ([NSThread isMainThread]) return HFWindowScreenOnMain(frame);
    // Capture only values, not the caller's stack or cancellation handle.
    __block HFWindowScreen sampled = {0};
    dispatch_group_t group = dispatch_group_create();
    dispatch_group_async(group, dispatch_get_main_queue(), ^{
        sampled = HFWindowScreenOnMain(frame);
    });
    long wait = dispatch_group_wait(group, dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC));
    HFWindowScreen result = {0};
    if (wait == 0) result = sampled;
    dispatch_release(group);
    return result;
}

// Revalidate the retained window and observed frame before every write.
// No automatic rollback or repeated mutation: a user may have moved the
// window in the meantime, and AX does not provide an atomic frame setter.
static BOOL HFGeometryTargetCurrent(AXUIElementRef ax, AXUIElementRef window,
                                    NSRunningApplication *target, pid_t pid,
                                    BOOL usedFocus, HFWindowRect expected,
                                    HFWindowScreen screen, uintptr_t handle) {
    if (HomeFlowWindowCancelled(handle)) return NO;
    HFWindowScreen again = HFWindowScreenSnapshot(expected);
    if (!again.valid || again.display != screen.display ||
        !HFFrameNear(again.area, screen.area, 0.0)) return NO;
    CFTypeRef current = NULL;
    AXError err = AXUIElementCopyAttributeValue(ax, usedFocus ? kAXFocusedWindowAttribute : kAXWindowsAttribute, &current);
    BOOL same = NO;
    if (err == kAXErrorSuccess && current) {
        if (usedFocus) {
            same = HFWindowHasPID((AXUIElementRef)current, pid) && CFEqual(current, window);
        } else if (CFGetTypeID(current) == CFArrayGetTypeID() && CFArrayGetCount((CFArrayRef)current) == 1) {
            AXUIElementRef only = (AXUIElementRef)CFArrayGetValueAtIndex((CFArrayRef)current, 0);
            same = HFWindowHasPID(only, pid) && CFEqual(only, window);
        }
    }
    if (current) CFRelease(current);
    HFWindowRect fresh;
    return same && AXIsProcessTrusted() && !target.hidden && !target.terminated &&
        [target isEqual:[NSRunningApplication runningApplicationWithProcessIdentifier:pid]] &&
        HFReadWindowFrame(window, &fresh) && HFFrameNear(fresh, expected, 0.0) &&
        HFWindowBoolean(window, kAXMinimizedAttribute) == 0 &&
        HFWindowBoolean(window, CFSTR("AXFullScreen")) == 0 &&
        !HomeFlowWindowCancelled(handle);
}

static BOOL HFGeometryReadback(AXUIElementRef window, NSRunningApplication *target,
                               HFWindowRect wanted, BOOL exactSize, uintptr_t handle,
                               HFWindowRect *observed) {
    for (int attempt = 0; attempt < 4; ++attempt) {
        if (target.hidden || target.terminated) break;
        HFWindowRect fresh;
        if (HFReadWindowFrame(window, &fresh) &&
            HFFrameNear(fresh, wanted, 1.0) &&
            (!exactSize || (fresh.width == wanted.width && fresh.height == wanted.height)) &&
            HFWindowBoolean(window, kAXMinimizedAttribute) == 0 &&
            HFWindowBoolean(window, CFSTR("AXFullScreen")) == 0) {
            *observed = fresh;
            return YES;
        }
        if (HomeFlowWindowCancelled(handle)) break;
        [NSThread sleepForTimeInterval:0.1];
    }
    return NO;
}

// 9 means a write was attempted but the requested final frame is unconfirmed.
// A second write is permitted only after confirming the intermediate frame.
static int HFPlaceSelectedWindow(AXUIElementRef ax, AXUIElementRef window,
                                 NSRunningApplication *target, pid_t pid,
                                 BOOL usedFocus, HFWindowPlacement placement,
                                 uintptr_t handle) {
    if (HomeFlowWindowCancelled(handle)) return 8;
    if (target.hidden || target.terminated ||
        HFWindowBoolean(window, kAXMinimizedAttribute) != 0 ||
        HFWindowBoolean(window, CFSTR("AXFullScreen")) != 0) return 6;
    HFWindowRect before, wanted, observed;
    if (!HFReadWindowFrame(window, &before)) return 6;
    HFWindowScreen screen = HFWindowScreenSnapshot(before);
    if (!screen.valid || !HFPlanWindowFrame(screen.area, before, placement, &wanted)) return 6;
    BOOL sizeNeeded = before.width != wanted.width || before.height != wanted.height;
    BOOL positionNeeded = fabs(before.x-wanted.x) > 1.0 || fabs(before.y-wanted.y) > 1.0;
    Boolean writable = false;
    if (sizeNeeded && (AXUIElementIsAttributeSettable(window, kAXSizeAttribute, &writable) != kAXErrorSuccess ||
        !writable)) return 6;
    writable = false;
    if (positionNeeded && (AXUIElementIsAttributeSettable(window, kAXPositionAttribute, &writable) != kAXErrorSuccess ||
        !writable)) return 6;

    // Avoid expanding a window beyond the selected display in the
    // intermediate state. Prefer moving first if resizing first won't fit.
    HFWindowRect resized = {before.x,before.y,wanted.width,wanted.height};
    HFWindowRect moved = {wanted.x,wanted.y,before.width,before.height};
    BOOL resizeFirst = sizeNeeded;
    if (sizeNeeded && positionNeeded) {
        HFWindowScreen first = HFWindowScreenSnapshot(resized);
        if (!first.valid || first.display != screen.display || !HFFrameNear(first.area,screen.area,0.0)) {
            HFWindowScreen second = HFWindowScreenSnapshot(moved);
            if (!second.valid || second.display != screen.display || !HFFrameNear(second.area,screen.area,0.0)) return 6;
            resizeFirst = NO;
        }
    }
    if (!HFGeometryTargetCurrent(ax,window,target,pid,usedFocus,before,screen,handle))
        return HomeFlowWindowCancelled(handle) ? 8 : 6;
    if (!sizeNeeded && !positionNeeded) return 0;
    HFWindowRect expected = before;
    BOOL attempted = NO;
    for (int step=0; step<2; ++step) {
        BOOL resize = step == 0 ? resizeFirst : !resizeFirst;
        if ((resize && !sizeNeeded) || (!resize && !positionNeeded)) continue;
        if (!HFGeometryTargetCurrent(ax,window,target,pid,usedFocus,expected,screen,handle))
            return attempted ? 9 : (HomeFlowWindowCancelled(handle) ? 8 : 6);
        HFWindowRect next = expected;
        AXValueRef value = NULL;
        CFStringRef attribute;
        if (resize) {
            CGSize z = CGSizeMake(wanted.width,wanted.height);
            value = AXValueCreate(kAXValueCGSizeType,&z);
            attribute = kAXSizeAttribute;
            next.width=wanted.width; next.height=wanted.height;
        } else {
            CGPoint p=CGPointMake(wanted.x,wanted.y);
            value = AXValueCreate(kAXValueCGPointType,&p);
            attribute = kAXPositionAttribute;
            next.x=wanted.x; next.y=wanted.y;
        }
        if (!value) return attempted ? 9 : 6;
        if (HomeFlowWindowCancelled(handle)) { CFRelease(value); return attempted ? 9 : 8; }
        attempted = YES;
        AXError err = AXUIElementSetAttributeValue(window,attribute,value);
        CFRelease(value);
        if (err != kAXErrorSuccess) return 9;
        // Unexpected auto-reposition or size constraints are not a success.
        if (!HFGeometryReadback(window,target,next,YES,handle,&observed)) return 9;
        expected = observed;
    }
    if (!HFFrameNear(expected,wanted,1.0) ||
        expected.width!=wanted.width || expected.height!=wanted.height) return 9;
    HFWindowScreen finalScreen=HFWindowScreenSnapshot(expected);
    if (!finalScreen.valid || finalScreen.display!=screen.display ||
        !HFFrameNear(finalScreen.area,screen.area,0.0)) return 9;
    return 0;
}

// One exact running application, one uniquely selected window. No menu
// shortcuts, synthesized keystrokes, application-specific scripts or quit.
int homeflow_set_matching_window(const char *raw, int operation, uintptr_t handle) {
    @autoreleasepool {
        if (HomeFlowWindowCancelled(handle)) return 8;
        if (!AXIsProcessTrusted()) return 1;
        if (!raw || operation < 0 || operation > 7) return 7;
        CFStringRef attribute = operation < 2 ? kAXMinimizedAttribute : CFSTR("AXFullScreen");
        int desired = operation == 0 || operation == 2 ? 1 : 0;
        CFBooleanRef desiredValue = desired ? kCFBooleanTrue : kCFBooleanFalse;
        NSData *data = [NSData dataWithBytes:raw length:strlen(raw)];
        id decoded = [NSJSONSerialization JSONObjectWithData:data options:0 error:NULL];
        if (![decoded isKindOfClass:[NSArray class]] || ![decoded count] || [decoded count] > 64) return 7;
        NSMutableSet *names = [NSMutableSet set];
        for (id value in decoded) {
            if (![value isKindOfClass:[NSString class]] || ![value length]) return 7;
            [names addObject:value];
        }
        NSRunningApplication *target = nil;
        for (NSRunningApplication *app in NSWorkspace.sharedWorkspace.runningApplications) {
            if (!HFWindowMatches(app, names)) continue;
            if (target) return 3;
            target = app;
        }
        if (!target || target.processIdentifier <= 0) return 2;
        if (HomeFlowWindowCancelled(handle)) return 8;
        pid_t pid = target.processIdentifier;
        AXUIElementRef ax = AXUIElementCreateApplication(pid);
        if (!ax) return 7;
        AXUIElementSetMessagingTimeout(ax, 1.0f);
        CFTypeRef focused = NULL, windows = NULL;
        AXUIElementRef window = NULL;
        int result = 6;
        BOOL usedFocus = NO;
        int restoreState = -1;
        AXError err = kAXErrorSuccess;
        if (operation == 1) {
            result = HFReadRestoreWindow(ax, pid, handle, &windows, &window, &restoreState);
            if (result != 0) goto done;
            result = 6;
        } else {
        err = AXUIElementCopyAttributeValue(ax, kAXFocusedWindowAttribute, &focused);
        if (err == kAXErrorAPIDisabled) { result = 1; goto done; }
        if (err == kAXErrorSuccess && focused && HFWindowHasPID((AXUIElementRef)focused, pid)) {
            window = (AXUIElementRef)focused;
            usedFocus = YES;
        } else {
            // Unsupported or missing focus is acceptable only if there is
            // exactly one window. Transport errors are not evidence of absence.
            if (err != kAXErrorNoValue && err != kAXErrorAttributeUnsupported) goto done;
            err = AXUIElementCopyAttributeValue(ax, kAXWindowsAttribute, &windows);
            if (err == kAXErrorAPIDisabled) { result = 1; goto done; }
            if (err != kAXErrorSuccess || !windows || CFGetTypeID(windows) != CFArrayGetTypeID()) goto done;
            CFIndex count = CFArrayGetCount((CFArrayRef)windows);
            if (!count) { result = 4; goto done; }
            if (count != 1) { result = 5; goto done; }
            window = (AXUIElementRef)CFArrayGetValueAtIndex((CFArrayRef)windows, 0);
        }
        }
        if (!HFWindowHasPID(window, pid) || target.terminated ||
            ![target isEqual:[NSRunningApplication runningApplicationWithProcessIdentifier:pid]]) goto done;
        AXUIElementSetMessagingTimeout(window, 1.0f);
        if (HomeFlowWindowCancelled(handle)) { result = 8; goto done; }
        if (operation >= 4) {
            HFWindowPlacement placement = operation == 4 ? HFWindowCenter : operation == 5 ? HFWindowLeft : operation == 6 ? HFWindowRight : HFWindowFill;
            result = HFPlaceSelectedWindow(ax, window, target, pid, usedFocus, placement, handle);
            goto done;
        }
        // Full-screen transitions on a minimized or unreadable window are
        // not attempted. Restore/minimize use an explicit state, never toggle.
        if (operation != 0 && target.hidden) goto done;
        if (operation >= 2 && HFWindowBoolean(window, kAXMinimizedAttribute) != 0) goto done;
        int before = HFWindowBoolean(window, attribute);
        if (operation == 1 && before != restoreState) goto done;
        if (before == desired) {
            if (operation == 1) {
                CFTypeRef all = NULL;
                AXUIElementRef selected = NULL;
                int state = -1;
                int selection = HFReadRestoreWindow(ax, pid, handle, &all, &selected, &state);
                BOOL same = selection == 0 && state == before && CFEqual(selected, window);
                if (all) CFRelease(all);
                if (!same) { result = selection == 0 ? 6 : selection; goto done; }
            }
            if (HomeFlowWindowCancelled(handle)) { result = 8; goto done; }
            if (target.terminated || (operation != 0 && target.hidden)) goto done;
            result = 0;
            goto done;
        }
        if (before < 0) goto done;
        Boolean writable = false;
        if (AXUIElementIsAttributeSettable(window, attribute, &writable) != kAXErrorSuccess || !writable) goto done;
        // Re-read selection immediately before mutation; never substitute a
        // different focused window or a newly opened window.
        if (HomeFlowWindowCancelled(handle)) { result = 8; goto done; }
        CFTypeRef current = NULL;
        BOOL same = NO;
        if (operation == 1) {
            AXUIElementRef selected = NULL;
            int state = -1;
            int selection = HFReadRestoreWindow(ax, pid, handle, &current, &selected, &state);
            same = selection == 0 && state == before && CFEqual(selected, window);
            if (selection != 0) result = selection;
        } else {
        err = AXUIElementCopyAttributeValue(ax, usedFocus ? kAXFocusedWindowAttribute : kAXWindowsAttribute, &current);
        if (err == kAXErrorSuccess && current) {
            if (usedFocus) {
                same = HFWindowHasPID((AXUIElementRef)current, pid) && CFEqual(current, window);
            } else if (CFGetTypeID(current) == CFArrayGetTypeID() && CFArrayGetCount((CFArrayRef)current) == 1) {
                AXUIElementRef only = (AXUIElementRef)CFArrayGetValueAtIndex((CFArrayRef)current, 0);
                same = HFWindowHasPID(only, pid) && CFEqual(only, window);
            }
        }
        }
        if (current) CFRelease(current);
        if (!same || !AXIsProcessTrusted() || target.terminated || (operation != 0 && target.hidden) ||
            ![target isEqual:[NSRunningApplication runningApplicationWithProcessIdentifier:pid]] ||
            !HFWindowHasPID(window, pid)) goto done;
        if (HomeFlowWindowCancelled(handle)) { result = 8; goto done; }
        if (AXUIElementSetAttributeValue(window, attribute, desiredValue) != kAXErrorSuccess) goto done;
        // Never retry a mutation after an uncertain result.
        // macOS may animate a full-screen transition. Poll only the same AX
        // element, bounded, and do not replay a write on timeout.
        for (int attempt = 0; attempt < 6; attempt++) {
            if (target.terminated || (operation != 0 && target.hidden)) break;
            if (HFWindowBoolean(window, attribute) == desired) { result = 0; break; }
            if (HomeFlowWindowCancelled(handle) || target.terminated) break;
            [NSThread sleepForTimeInterval:0.1];
        }
    done:
        if (focused) CFRelease(focused);
        if (windows) CFRelease(windows);
        CFRelease(ax);
        return result;
    }
}
