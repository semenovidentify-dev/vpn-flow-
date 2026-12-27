//go:build darwin && cgo

package main

/*
#cgo CFLAGS: -fblocks
#cgo LDFLAGS: -framework WebKit -framework AppKit -framework Foundation -framework ApplicationServices -framework CoreGraphics
#include <stdlib.h>
void homeflow_run_app(void);
void homeflow_window_key(const char *);
void homeflow_stop_app(void);
char *homeflow_main_bundle_id(void);
char *homeflow_main_bundle_path(void);
char *homeflow_running_bundle_id(void);
int homeflow_probe_finder(int*,int*,long*,int*,int*);
int homeflow_frontmost_pid(void);
char *homeflow_app_name(int);
char *homeflow_app_bundle_id(int);
char *homeflow_app_bundle_path(int);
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
 appKitReady.Store(false)
}
func stopNativeApplication(){appKitReady.Store(false);C.homeflow_stop_app()}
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
func nativePermissionBundleIdentity()object{
 return object{
  "appkit_ready":appKitReady.Load(),
  "reopen_events":reopenEvents.Load(),
  "bundle_id":nativeString(C.homeflow_main_bundle_id()),
  "bundle_path":nativeString(C.homeflow_main_bundle_path()),
  "running_bundle_id":nativeString(C.homeflow_running_bundle_id()),
 }
}
func nativeApplicationIdentity()object{
 result:=nativePermissionBundleIdentity()
 result["frontmost_pid"]=nativeFrontmostPID()
 return result
}

//export HomeFlowPermissionTargetReady
func HomeFlowPermissionTargetReady() C.int {
 if _,err:=permissionTargetBundlePath();err!=nil{return 0}
 return 1
}

// These AppKit queries do not launch subprocesses or ask for permissions.
func nativeFrontmostPID()int32{if !appKitReady.Load(){return 0};return int32(C.homeflow_frontmost_pid())}
func nativeAppName(pid int32)string{return nativeString(C.homeflow_app_name(C.int(pid)))}
func nativeFinderProbe()object{
 var pid,code,before,after C.int
 var windows C.long
 state:=C.homeflow_probe_finder(&pid,&code,&windows,&before,&after)
 r:=object{"trust_before":before!=0,"trust_after":after!=0,"attempted":state!=2}
 switch state{
 case 0:
  r["status"]="pass";r["pid"]=int(pid);r["ax_code"]=int(code);r["windows"]=int(windows)
  r["message"]="Finder ответил на прямой запрос Accessibility. Содержимое окон не читалось."
 case 1:
  r["status"]="blocked";r["pid"]=int(pid);r["ax_code"]=int(code)
  r["message"]="macOS отклонила реальный запрос к Finder (AX API disabled)."
 case 2:
  r["status"]="unavailable";r["message"]="Finder не найден однозначно; межпроцессная проверка не выполнена."
 default:
  r["status"]="failed";r["pid"]=int(pid);r["ax_code"]=int(code)
  r["message"]="Прямой запрос к Finder не подтверждён; код AX нужно оценить отдельно от статуса разрешения."
 }
 return ok(r)
}

func nativeAppBundleID(pid int32)string{return nativeString(C.homeflow_app_bundle_id(C.int(pid)))}


func nativeAppBundlePath(pid int32)string{return nativeString(C.homeflow_app_bundle_path(C.int(pid)))}

func prepareWindow(token string) {
 p:=C.CString(token)
 defer C.free(unsafe.Pointer(p))
 C.homeflow_window_key(p)
}
