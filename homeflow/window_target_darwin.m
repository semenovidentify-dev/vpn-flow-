//go:build darwin && cgo

#import <AppKit/AppKit.h>
#import <ApplicationServices/ApplicationServices.h>
#import <Foundation/Foundation.h>
#include <string.h>
#include <stdint.h>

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

// One exact running application, one focused or sole window. No menu
// shortcuts, synthesized keystrokes, application-specific scripts or quit.
int homeflow_set_matching_window(const char *raw, int operation, uintptr_t handle) {
    @autoreleasepool {
        if (HomeFlowWindowCancelled(handle)) return 8;
        if (!AXIsProcessTrusted()) return 1;
        if (!raw || operation < 0 || operation > 3) return 7;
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
        AXError err = AXUIElementCopyAttributeValue(ax, kAXFocusedWindowAttribute, &focused);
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
        if (!HFWindowHasPID(window, pid) || target.terminated ||
            ![target isEqual:[NSRunningApplication runningApplicationWithProcessIdentifier:pid]]) goto done;
        AXUIElementSetMessagingTimeout(window, 1.0f);
        if (HomeFlowWindowCancelled(handle)) { result = 8; goto done; }
        // Full-screen transitions on a minimized or unreadable window are
        // not attempted. Restore/minimize use an explicit state, never toggle.
        if (operation != 0 && target.hidden) goto done;
        if (operation >= 2 && HFWindowBoolean(window, kAXMinimizedAttribute) != 0) goto done;
        int before = HFWindowBoolean(window, attribute);
        if (before == desired) {
            // A visible focused window does not prove which of several
            // minimized windows the user meant to restore.
            if (operation == 1 && usedFocus) {
                CFTypeRef all = NULL;
                AXError allErr = AXUIElementCopyAttributeValue(ax, kAXWindowsAttribute, &all);
                BOOL sole = allErr == kAXErrorSuccess && all &&
                    CFGetTypeID(all) == CFArrayGetTypeID() &&
                    CFArrayGetCount((CFArrayRef)all) == 1 &&
                    CFEqual(CFArrayGetValueAtIndex((CFArrayRef)all, 0), window);
                if (all) CFRelease(all);
                if (!sole) { result = 5; goto done; }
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
        err = AXUIElementCopyAttributeValue(ax, usedFocus ? kAXFocusedWindowAttribute : kAXWindowsAttribute, &current);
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
