//go:build darwin && cgo

#import <AppKit/AppKit.h>
#import <WebKit/WebKit.h>
#import <ApplicationServices/ApplicationServices.h>
#import <CoreGraphics/CoreGraphics.h>
#import <Foundation/Foundation.h>
#import <dispatch/dispatch.h>
#include <string.h>
#include <stdatomic.h>
#include <stdbool.h>

static atomic_bool HFWorkspaceReady = false;

extern void HomeFlowDidLaunch(void);
extern void HomeFlowDidReopen(void);
extern void HomeFlowDidRequestQuit(void);
extern int HomeFlowPermissionTargetReady(void);

static NSString *initialKey;
void homeflow_window_key(const char *key) {
    initialKey = [[NSString alloc] initWithUTF8String:key];
}
static NSString *const startURL = @"http://127.0.0.1:8766/";

@interface HFApplicationDelegate : NSObject <NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandlerWithReply>
@property(retain) NSWindow *window;
@end
@implementation HFApplicationDelegate
- (void)applicationDidFinishLaunching:(NSNotification *)notification {
    NSMenu *menu = [[NSMenu alloc] initWithTitle:@"Home Flow"];
    NSMenuItem *show = [[NSMenuItem alloc] initWithTitle:@"Открыть Home Flow" action:@selector(showHomeFlow:) keyEquivalent:@""];
    show.target = self;
    [menu addItem:show];
    [menu addItem:[NSMenuItem separatorItem]];
    NSMenuItem *access = [[NSMenuItem alloc] initWithTitle:@"Запросить универсальный доступ" action:@selector(requestAX:) keyEquivalent:@""];
    access.target = self;
    [menu addItem:access]; [access release];
    NSMenuItem *screen = [[NSMenuItem alloc] initWithTitle:@"Запросить доступ к экрану" action:@selector(requestScreen:) keyEquivalent:@""];
    screen.target = self;
    [menu addItem:screen]; [screen release];
    [menu addItem:[NSMenuItem separatorItem]];
    NSMenuItem *quit = [[NSMenuItem alloc] initWithTitle:@"Завершить Home Flow" action:@selector(quitHomeFlow:) keyEquivalent:@""];
    quit.target = self;
    [menu addItem:quit];
    quit.keyEquivalent = @"q";
    NSMenu *bar = [[[NSMenu alloc] init] autorelease];
    [bar addItemWithTitle:@"" action:NULL keyEquivalent:@""].submenu = menu;
    NSMenu *edit = [[[NSMenu alloc] initWithTitle:@"Правка"] autorelease];
    [edit addItemWithTitle:@"Отменить" action:@selector(undo:) keyEquivalent:@"z"];
    [edit addItemWithTitle:@"Вырезать" action:@selector(cut:) keyEquivalent:@"x"];
    [edit addItemWithTitle:@"Копировать" action:@selector(copy:) keyEquivalent:@"c"];
    [edit addItemWithTitle:@"Вставить" action:@selector(paste:) keyEquivalent:@"v"];
    [edit addItemWithTitle:@"Выбрать всё" action:@selector(selectAll:) keyEquivalent:@"a"];
    [bar addItemWithTitle:@"" action:NULL keyEquivalent:@""].submenu = edit;
    NSApp.mainMenu = bar;

    NSRect rect = NSMakeRect(0,0,1100,720);
    self.window = [[[NSWindow alloc] initWithContentRect:rect styleMask:
        NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskMiniaturizable|NSWindowStyleMaskResizable
        backing:NSBackingStoreBuffered defer:NO] autorelease];
    self.window.releasedWhenClosed = NO;
    self.window.title = @"Home Flow";
    self.window.collectionBehavior = NSWindowCollectionBehaviorFullScreenPrimary;
    self.window.contentMinSize = NSMakeSize(500,400);
    [self.window center];
    [self.window setFrameAutosaveName:@"Main"];
    WKWebViewConfiguration *config = [[[WKWebViewConfiguration alloc] init] autorelease];
    config.mediaTypesRequiringUserActionForPlayback = WKAudiovisualMediaTypeNone;
    if (@available(macOS 14.0,*)) config.preferences.inactiveSchedulingPolicy = WKInactiveSchedulingPolicyNone;
    [config.userContentController addScriptMessageHandlerWithReply:self contentWorld:WKContentWorld.pageWorld name:@"window"];
    WKWebView *view = [[[WKWebView alloc] initWithFrame:rect configuration:config] autorelease];
    view.navigationDelegate = self;
    view.UIDelegate = self;
    self.window.contentView = view;
    NSMutableURLRequest *request = [NSMutableURLRequest requestWithURL:[NSURL URLWithString:startURL]];
    [request setValue:initialKey forHTTPHeaderField:@"X-Home-Flow"];
    [view loadRequest:request];
    [self showHomeFlow:nil];
    [show release]; [quit release]; [menu release];
    HomeFlowDidLaunch();
}
- (BOOL)applicationShouldHandleReopen:(NSApplication *)sender hasVisibleWindows:(BOOL)flag {
    HomeFlowDidReopen();
    [self showHomeFlow:nil];
    return NO;
}
- (void)showHomeFlow:(id)sender {
    [self.window makeKeyAndOrderFront:nil];
    [NSApp activateIgnoringOtherApps:YES];
}
- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)sender { return YES; }
- (void)webView:(WKWebView *)view decidePolicyForNavigationAction:(WKNavigationAction *)action decisionHandler:(void (^)(WKNavigationActionPolicy))answer {
    BOOL valid = action.targetFrame.mainFrame && [action.request.URL.absoluteString isEqualToString:startURL]
        && [[action.request valueForHTTPHeaderField:@"X-Home-Flow"] isEqualToString:initialKey];
    answer(valid ? WKNavigationActionPolicyAllow : WKNavigationActionPolicyCancel);
}
- (void)webView:(WKWebView *)view requestMediaCapturePermissionForOrigin:(WKSecurityOrigin *)origin initiatedByFrame:(WKFrameInfo *)frame type:(WKMediaCaptureType)type decisionHandler:(void (^)(WKPermissionDecision))answer {
    BOOL valid = frame.mainFrame && [origin.host isEqualToString:@"127.0.0.1"] && origin.port==8766 && [origin.protocol isEqualToString:@"http"];
    answer(valid && type==WKMediaCaptureTypeMicrophone ? WKPermissionDecisionPrompt : WKPermissionDecisionDeny);
}
- (void)webView:(WKWebView *)view runJavaScriptConfirmPanelWithMessage:(NSString *)message initiatedByFrame:(WKFrameInfo *)frame completionHandler:(void (^)(BOOL))answer {
    NSAlert *alert = [[[NSAlert alloc] init] autorelease];
    alert.messageText = message;
    [alert addButtonWithTitle:@"OK"];
    [alert addButtonWithTitle:@"Отмена"];
    answer([alert runModal]==NSAlertFirstButtonReturn);
}
- (void)userContentController:(WKUserContentController *)c didReceiveScriptMessage:(WKScriptMessage *)m replyHandler:(void (^)(id,NSString *))reply {
    if (!m.frameInfo.mainFrame || ![m.webView.URL.absoluteString isEqualToString:startURL] || ![m.body isKindOfClass:NSString.class]) { reply(nil,@"Invalid origin"); return; }
    BOOL full = (self.window.styleMask & NSWindowStyleMaskFullScreen)!=0;
    if ([m.body isEqual:@"status"]) {
        reply(@{@"full":@(full), @"visible":@(self.window.isVisible), @"regular":@(NSApp.activationPolicy==NSApplicationActivationPolicyRegular),
                @"idle":@(CGEventSourceSecondsSinceLastEventType(kCGEventSourceStateCombinedSessionState,kCGAnyInputEventType))},nil);
    } else if ([m.body isEqual:@"fullscreen"] || [m.body isEqual:@"normal"]) {
        if (full != [m.body isEqual:@"fullscreen"]) [self.window toggleFullScreen:nil];
        reply(@YES,nil);
    } else if ([m.body isEqual:@"minimize"]) {
        [self.window miniaturize:nil];
        reply(@YES,nil);
    } else reply(nil,@"Unknown window action");
}
// Explicit native menu actions only. No timer, no second settings open,
// no claim that the asynchronous prompt already granted permission.
- (BOOL)permissionTargetReady {
    if (HomeFlowPermissionTargetReady()) return YES;
    NSAlert *alert = [[NSAlert alloc] init];
    alert.messageText = @"Неверная копия Home Flow";
    alert.informativeText = @"Запусти установленный Home Flow из папки Applications. Не добавляй временную копию или AppTranslocation в разрешения.";
    [alert addButtonWithTitle:@"OK"];
    [alert runModal];
    [alert release];
    return NO;
}
- (void)requestAX:(id)sender {
    if (![self permissionTargetReady] || AXIsProcessTrusted()) return;
    NSDictionary *options = @{(__bridge NSString *)kAXTrustedCheckOptionPrompt:@YES};
    AXIsProcessTrustedWithOptions((__bridge CFDictionaryRef)options);
}
- (void)requestScreen:(id)sender {
    if (![self permissionTargetReady]) return;
    if (!CGPreflightScreenCaptureAccess()) CGRequestScreenCaptureAccess();
}
- (void)quitHomeFlow:(id)sender { HomeFlowDidRequestQuit(); }
- (NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication *)sender {
    HomeFlowDidRequestQuit();
    return NSTerminateCancel;
}
- (void)dealloc {
    [_window release];
    [super dealloc];
}
@end

void homeflow_run_app(void) {
    @autoreleasepool {
        NSApplication *app = [NSApplication sharedApplication];
        // Create the notification-backed singleton on the main run loop.
        [NSWorkspace sharedWorkspace];
        atomic_store(&HFWorkspaceReady, true);
        [app setActivationPolicy:NSApplicationActivationPolicyRegular];
        HFApplicationDelegate *delegate = [[HFApplicationDelegate alloc] init];
        app.delegate = delegate;
        [app run];
        atomic_store(&HFWorkspaceReady, false);
        app.delegate = nil;
        [delegate release];
    }
}
static void stop_on_main(void *unused) {
    @autoreleasepool {
        atomic_store(&HFWorkspaceReady, false);
        [NSApp stop:nil];
        // stop: exits after AppKit processes an event; wake a quiet event loop.
        NSEvent *event = [NSEvent otherEventWithType:NSEventTypeApplicationDefined location:NSZeroPoint modifierFlags:0 timestamp:0 windowNumber:0 context:nil subtype:0 data1:0 data2:0];
        [NSApp postEvent:event atStart:YES];
    }
}
void homeflow_stop_app(void) { dispatch_async_f(dispatch_get_main_queue(), NULL, stop_on_main); }
char *homeflow_main_bundle_id(void) {
    @autoreleasepool {
        NSString *s = NSBundle.mainBundle.bundleIdentifier;
        return s ? strdup(s.UTF8String) : NULL;
    }
}
char *homeflow_main_bundle_path(void) {
    @autoreleasepool {
        NSString *s = NSBundle.mainBundle.bundlePath;
        return s ? strdup(s.UTF8String) : NULL;
    }
}
char *homeflow_running_bundle_id(void) {
    @autoreleasepool {
        NSString *s = NSRunningApplication.currentApplication.bundleIdentifier;
        return s ? strdup(s.UTF8String) : NULL;
    }
}

// Read-only cross-process probe. The Finder PID is selected by its exact
// system bundle identifier rather than whatever window happens to be active.
// Never enumerate titles, file names, or window content.
int homeflow_probe_finder(int *outPid, int *outCode, long *outWindows, int *trustedBefore, int *trustedAfter) {
    @autoreleasepool {
        *outPid = 0; *outCode = 0; *outWindows = -1;
        // Explicit diagnostic only. The OS remains the authorization boundary.
        // Do not infer the result of a real AX request from a separate status API.
        *trustedBefore = AXIsProcessTrusted() ? 1 : 0;
        *trustedAfter = *trustedBefore;
        NSArray<NSRunningApplication *> *apps = [NSRunningApplication runningApplicationsWithBundleIdentifier:@"com.apple.finder"];
        if (apps.count != 1) return 2;
        NSRunningApplication *finder = apps.firstObject;
        *outPid = finder.processIdentifier;
        if (*outPid <= 0 || finder.terminated) return 2;
        AXUIElementRef target = AXUIElementCreateApplication(*outPid);
        if (!target) { *outCode = kAXErrorFailure; return 3; }
        AXUIElementSetMessagingTimeout(target, 1.5f);
        CFTypeRef value = NULL;
        AXError err = AXUIElementCopyAttributeValue(target, kAXWindowsAttribute, &value);
        *outCode = err;
        *trustedAfter = AXIsProcessTrusted() ? 1 : 0;
        int result = err == kAXErrorAPIDisabled ? 1 : 3;
        if (err == kAXErrorSuccess && value && CFGetTypeID(value) == CFArrayGetTypeID()) {
            *outWindows = CFArrayGetCount((CFArrayRef)value);
            result = 0;
        }
        if (value) CFRelease(value);
        CFRelease(target);
        return result;
    }
}

static void frontmost_on_main(void *result) {
    @autoreleasepool {
        NSRunningApplication *app = NSWorkspace.sharedWorkspace.frontmostApplication;
        *(int *)result = app && !app.terminated ? app.processIdentifier : 0;
    }
}
int homeflow_frontmost_pid(void) {
    // NSWorkspace observes activation notifications on the thread where its
    // singleton is created. HTTP goroutines have no Cocoa run loop: creating
    // it there left frontmostApplication permanently stuck on the first app.
    int pid = 0;
    // HTTP can be queried before launch; unit tests have no AppKit run loop.
    if (!atomic_load(&HFWorkspaceReady)) return 0;
    if ([NSThread isMainThread]) frontmost_on_main(&pid);
    else {
        // The AppKit run loop can be stopping or busy in a permission dialog.
        // Never block a server goroutine indefinitely, and never leave a
        // pointer to a returned stack frame in the main queue.
        __block int sampledPID = 0;
        dispatch_group_t group = dispatch_group_create();
        dispatch_group_async(group, dispatch_get_main_queue(), ^{
            if (atomic_load(&HFWorkspaceReady)) frontmost_on_main(&sampledPID);
        });
        long status = dispatch_group_wait(group, dispatch_time(DISPATCH_TIME_NOW, 1500 * NSEC_PER_MSEC));
        if (status == 0) pid = sampledPID;
        dispatch_release(group);
    }
    return pid;
}
char *homeflow_app_bundle_id(int pid) {
    @autoreleasepool {
        NSRunningApplication *app = [NSRunningApplication runningApplicationWithProcessIdentifier:pid];
        NSString *s = app && !app.terminated ? app.bundleIdentifier : nil;
        return s ? strdup(s.UTF8String) : NULL;
    }
}
char *homeflow_app_name(int pid) {
    @autoreleasepool {
        if (pid <= 0) return NULL;
        NSRunningApplication *app = [NSRunningApplication runningApplicationWithProcessIdentifier:pid];
        NSString *name = app && !app.terminated ? app.localizedName : nil;
        return name ? strdup(name.UTF8String) : NULL;
    }
}


char *homeflow_app_bundle_path(int pid) {
 @autoreleasepool {
  if (pid <= 0) return NULL;
  NSRunningApplication *app = [NSRunningApplication runningApplicationWithProcessIdentifier:pid];
  NSString *path = app && !app.terminated && app.finishedLaunching ? app.bundleURL.path : nil;
  return path ? strdup(path.UTF8String) : NULL;
 }
}
