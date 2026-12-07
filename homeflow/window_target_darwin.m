//go:build darwin && cgo

#import <AppKit/AppKit.h>
#import <ApplicationServices/ApplicationServices.h>
#import <Foundation/Foundation.h>
#include <string.h>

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

static BOOL HFWindowMinimized(AXUIElementRef window) {
    CFTypeRef value = NULL;
    AXError err = AXUIElementCopyAttributeValue(window, kAXMinimizedAttribute, &value);
    BOOL result = err == kAXErrorSuccess && value == kCFBooleanTrue;
    if (value) CFRelease(value);
    return result;
}

// One exact running application, one focused or sole window. No menu
// shortcuts, synthesized keystrokes, application-specific scripts or quit.
int homeflow_minimize_matching_window(const char *raw) {
    @autoreleasepool {
        if (!AXIsProcessTrusted()) return 1;
        if (!raw) return 7;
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
        pid_t pid = target.processIdentifier;
        AXUIElementRef ax = AXUIElementCreateApplication(pid);
        if (!ax) return 7;
        AXUIElementSetMessagingTimeout(ax, 1.0f);
        CFTypeRef focused = NULL, windows = NULL;
        AXUIElementRef window = NULL;
        int result = 6;
        AXError err = AXUIElementCopyAttributeValue(ax, kAXFocusedWindowAttribute, &focused);
        if (err == kAXErrorAPIDisabled) { result = 1; goto done; }
        if (err == kAXErrorSuccess && focused && HFWindowHasPID((AXUIElementRef)focused, pid)) {
            window = (AXUIElementRef)focused;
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
        if (HFWindowMinimized(window)) { result = 0; goto done; }
        Boolean writable = false;
        if (AXUIElementIsAttributeSettable(window, kAXMinimizedAttribute, &writable) != kAXErrorSuccess || !writable) goto done;
        if (!AXIsProcessTrusted() || target.terminated || !HFWindowHasPID(window, pid)) goto done;
        if (AXUIElementSetAttributeValue(window, kAXMinimizedAttribute, kCFBooleanTrue) != kAXErrorSuccess) goto done;
        // Never retry a mutation after an uncertain result.
        if (HFWindowMinimized(window)) result = 0;
    done:
        if (focused) CFRelease(focused);
        if (windows) CFRelease(windows);
        CFRelease(ax);
        return result;
    }
}
