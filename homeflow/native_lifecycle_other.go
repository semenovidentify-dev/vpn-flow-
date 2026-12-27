//go:build !darwin || !cgo

package main
import "log"

func runNativeApplication(bool,func(),func()){log.Print("AppKit is unavailable in this build")}
func stopNativeApplication(){}
func nativeApplicationIdentity()object{return object{"appkit_ready":false,"reopen_events":0,"bundle_id":"","bundle_path":"","running_bundle_id":""}}

func nativeFinderProbe()object{return ok(object{"status":"unavailable","message":"Проверка доступна только в нативной сборке macOS."})}

func nativeFrontmostPID()int32{return 0}
func nativeAppName(int32)string{return ""}

func nativeAppBundleID(int32)string{return ""}


func nativeAppBundlePath(int32)string{return ""}

func nativePermissionBundleIdentity()object{return nativeApplicationIdentity()}

func prepareWindow(string){}
