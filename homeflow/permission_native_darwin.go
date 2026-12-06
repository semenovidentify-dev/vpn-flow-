//go:build darwin && cgo

package main

/*
#cgo LDFLAGS: -framework ApplicationServices -framework CoreGraphics
#include <ApplicationServices/ApplicationServices.h>
#include <CoreGraphics/CoreGraphics.h>
static int homeflow_ax_trusted(void) {
    return AXIsProcessTrusted() ? 1 : 0;
}
static int homeflow_screen_trusted(void) {
    return CGPreflightScreenCaptureAccess() ? 1 : 0;
}
*/
import "C"

// Direct Apple SDK calls, from the actual Home Flow process. No prompts,
// no private APIs, no dependency on dynamically loaded CF global symbols.
func nativePermissionState()(ax,screen string){
 ax="denied";if C.homeflow_ax_trusted()==1{ax="granted"}
 screen="denied";if C.homeflow_screen_trusted()==1{screen="granted"}
 return
}
