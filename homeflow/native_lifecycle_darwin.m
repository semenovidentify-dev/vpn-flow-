//go:build darwin && cgo

#import <AppKit/AppKit.h>
#import <Foundation/Foundation.h>
#import <dispatch/dispatch.h>
#include <string.h>

extern void HomeFlowDidLaunch(void);
extern void HomeFlowDidReopen(void);
extern void HomeFlowDidRequestQuit(void);

@interface HFApplicationDelegate : NSObject <NSApplicationDelegate>
@property(nonatomic, retain) NSStatusItem *statusItem;
@end

@implementation HFApplicationDelegate
- (void)applicationDidFinishLaunching:(NSNotification *)notification {
    self.statusItem = [[NSStatusBar systemStatusBar] statusItemWithLength:NSVariableStatusItemLength];
    NSStatusBarButton *button = self.statusItem.button;
    NSImage *image = [NSImage imageWithSystemSymbolName:@"house" accessibilityDescription:@"Home Flow"];
    if (image) { image.template = YES; button.image = image; }
    else { button.title = @"HF"; }
    button.toolTip = @"Home Flow";
    NSMenu *menu = [[NSMenu alloc] initWithTitle:@"Home Flow"];
    NSMenuItem *show = [[NSMenuItem alloc] initWithTitle:@"Открыть Home Flow" action:@selector(showHomeFlow:) keyEquivalent:@""];
    show.target = self;
    [menu addItem:show];
    [menu addItem:[NSMenuItem separatorItem]];
    NSMenuItem *quit = [[NSMenuItem alloc] initWithTitle:@"Завершить Home Flow" action:@selector(quitHomeFlow:) keyEquivalent:@""];
    quit.target = self;
    [menu addItem:quit];
    self.statusItem.menu = menu;
    [show release]; [quit release]; [menu release];
    HomeFlowDidLaunch();
}
- (BOOL)applicationShouldHandleReopen:(NSApplication *)sender hasVisibleWindows:(BOOL)flag {
    HomeFlowDidReopen();
    return NO;
}
- (void)showHomeFlow:(id)sender { HomeFlowDidReopen(); }
- (void)quitHomeFlow:(id)sender { HomeFlowDidRequestQuit(); }
- (NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication *)sender {
    HomeFlowDidRequestQuit();
    return NSTerminateCancel;
}
- (void)dealloc {
    if (_statusItem) [[NSStatusBar systemStatusBar] removeStatusItem:_statusItem];
    [_statusItem release];
    [super dealloc];
}
@end

void homeflow_run_app(void) {
    @autoreleasepool {
        NSApplication *app = [NSApplication sharedApplication];
        [app setActivationPolicy:NSApplicationActivationPolicyAccessory];
        HFApplicationDelegate *delegate = [[HFApplicationDelegate alloc] init];
        app.delegate = delegate;
        [app run];
        app.delegate = nil;
        [delegate release];
    }
}
static void stop_on_main(void *unused) {
    @autoreleasepool {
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
