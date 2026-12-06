//go:build darwin && cgo

package main

/*
#cgo LDFLAGS: -framework AppKit -framework Foundation
#include <stdlib.h>
void homeflow_run_app(void);
void homeflow_stop_app(void);
char *homeflow_main_bundle_id(void);
char *homeflow_main_bundle_path(void);
char *homeflow_running_bundle_id(void);
*/
import "C"

import (
 "runtime"
 "sync/atomic"
 "unsafe"
)

// Go's init is executed on the initial OS thread. Keep main on that thread
// for AppKit. HTTP and voice/automation work continue on Go goroutines.
func init(){runtime.LockOSThread()}

var appKitReady atomic.Bool
var reopenEvents atomic.Uint64
var browserLaunching atomic.Bool
var nativeOpenBrowser func()
var nativeShutdown func()
var showAtLaunch bool

func runNativeApplication(show bool,openBrowser,shutdown func()){
 nativeOpenBrowser=openBrowser;nativeShutdown=shutdown;showAtLaunch=show
 C.homeflow_run_app()
}
func stopNativeApplication(){C.homeflow_stop_app()}
func openNativeBrowser(){
 if nativeOpenBrowser==nil||!browserLaunching.CompareAndSwap(false,true){return}
 go func(){defer browserLaunching.Store(false);nativeOpenBrowser()}()
}
//export HomeFlowDidLaunch
func HomeFlowDidLaunch(){
 appKitReady.Store(true)
 if showAtLaunch{openNativeBrowser()}
}
//export HomeFlowDidReopen
func HomeFlowDidReopen(){reopenEvents.Add(1);openNativeBrowser()}
//export HomeFlowDidRequestQuit
func HomeFlowDidRequestQuit(){if nativeShutdown!=nil{go nativeShutdown()}}
func nativeString(p *C.char)string{if p==nil{return ""};defer C.free(unsafe.Pointer(p));return C.GoString(p)}
func nativeApplicationIdentity()object{
 return object{
  "appkit_ready":appKitReady.Load(),
  "reopen_events":reopenEvents.Load(),
  "bundle_id":nativeString(C.homeflow_main_bundle_id()),
  "bundle_path":nativeString(C.homeflow_main_bundle_path()),
  "running_bundle_id":nativeString(C.homeflow_running_bundle_id()),
 }
}
