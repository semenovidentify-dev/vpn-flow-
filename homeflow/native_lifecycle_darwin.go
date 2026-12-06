//go:build darwin && cgo

package main

/*
#cgo LDFLAGS: -framework AppKit -framework Foundation -framework ApplicationServices -framework CoreGraphics
#include <stdlib.h>
void homeflow_run_app(void);
void homeflow_stop_app(void);
char *homeflow_main_bundle_id(void);
char *homeflow_main_bundle_path(void);
char *homeflow_running_bundle_id(void);
int homeflow_probe_finder(int*,int*,long*);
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

func nativeFinderProbe()object{
 var pid,code C.int
 var windows C.long
 state:=C.homeflow_probe_finder(&pid,&code,&windows)
 switch state{
 case 0:return ok(object{"status":"pass","pid":int(pid),"ax_code":int(code),"windows":int(windows),"message":"Finder ответил на прямой запрос Accessibility. Содержимое окон не читалось."})
 case 1:return ok(object{"status":"blocked","message":"macOS не подтверждает универсальный доступ для текущего процесса. Запрос к Finder не выполнялся."})
 case 2:return ok(object{"status":"unavailable","message":"Finder не найден однозначно; проверка не выполнена."})
 default:return ok(object{"status":"failed","pid":int(pid),"ax_code":int(code),"message":"Разрешение есть, но прямой запрос к Finder не подтверждён."})
 }
}
