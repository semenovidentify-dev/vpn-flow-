//go:build darwin

package main

import (
 "fmt"
 "sync"
 "unsafe"
 "github.com/ebitengine/purego"
)

// These are the public, read-only/request APIs of the current Home Flow process,
// not a child osascript process. A request never grants permission by itself.
type permissionAPI struct{
 axCheck func()uint8
 axPrompt func(uintptr)uint8
 screenCheck func()bool
 screenPrompt func()bool
 dictCreate func(uintptr,*uintptr,*uintptr,int64,uintptr,uintptr)uintptr
 release func(uintptr)
 promptKey uintptr
 trueValue uintptr
}
var permOnce sync.Once
var permAPI permissionAPI
var permErr error
func loadPermissionAPI()(p permissionAPI,err error){
 defer func(){if r:=recover();r!=nil{err=fmt.Errorf("Системный API разрешений недоступен")}}()
 ax,e:=purego.Dlopen("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices",purego.RTLD_LAZY|purego.RTLD_GLOBAL);if e!=nil{return p,e}
 cg,e:=purego.Dlopen("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics",purego.RTLD_LAZY|purego.RTLD_GLOBAL);if e!=nil{return p,e}
 cf,e:=purego.Dlopen("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation",purego.RTLD_LAZY|purego.RTLD_GLOBAL);if e!=nil{return p,e}
 purego.RegisterLibFunc(&p.axCheck,ax,"AXIsProcessTrusted")
 purego.RegisterLibFunc(&p.axPrompt,ax,"AXIsProcessTrustedWithOptions")
 purego.RegisterLibFunc(&p.screenCheck,cg,"CGPreflightScreenCaptureAccess")
 purego.RegisterLibFunc(&p.screenPrompt,cg,"CGRequestScreenCaptureAccess")
 purego.RegisterLibFunc(&p.dictCreate,cf,"CFDictionaryCreate")
 purego.RegisterLibFunc(&p.release,cf,"CFRelease")
 key,e:=purego.Dlsym(ax,"kAXTrustedCheckOptionPrompt");if e!=nil{return p,e}
 truth,e:=purego.Dlsym(cf,"kCFBooleanTrue");if e!=nil{return p,e}
 p.promptKey=*(*uintptr)(unsafe.Pointer(key));p.trueValue=*(*uintptr)(unsafe.Pointer(truth))
 if p.promptKey==0||p.trueValue==0{return p,fmt.Errorf("Системные константы недоступны")}
 return p,nil
}
func currentPermissionAPI()(permissionAPI,error){permOnce.Do(func(){permAPI,permErr=loadPermissionAPI()});return permAPI,permErr}
func nativePermissionState()(ax,screen string){
 p,e:=currentPermissionAPI();if e!=nil{return "unknown","unknown"}
 ax="denied";if p.axCheck()!=0{ax="granted"}
 screen="denied";if p.screenCheck(){screen="granted"}
 return
}
func nativePermissionRequest(kind string)string{
 p,e:=currentPermissionAPI();if e!=nil{return "unknown"}
 switch kind{
 case "accessibility":
  if p.axCheck()!=0{return "granted"}
  k,v:=p.promptKey,p.trueValue
  d:=p.dictCreate(0,&k,&v,1,0,0);if d==0{return "unknown"};defer p.release(d)
  if p.axPrompt(d)!=0{return "granted"};return "requested"
 case "screen":
  if p.screenCheck(){return "granted"}
  if p.screenPrompt(){return "granted"};return "requested"
 }
 return "unknown"
}
