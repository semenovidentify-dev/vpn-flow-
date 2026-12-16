package main

import (
 "context"
 "crypto/sha256"
 "encoding/hex"
 "errors"
 "sort"
 "strings"
)

const modulesAPI=1

// Only statically registered, trusted Go functions. No dynamic code loading,
// arbitrary command execution, external module discovery or remote ingress.
type moduleSkill struct{
 name,permission string
 args []string
 run func(context.Context,map[string]string)object
}
type moduleRegistry struct{skills map[string]moduleSkill}
func newModuleRegistry(list ...moduleSkill)*moduleRegistry{
 r:=&moduleRegistry{skills:map[string]moduleSkill{}}
 for _,s:=range list{
  if s.name==""||s.run==nil{panic("invalid module skill")}
  if _,ok:=r.skills[s.name];ok{panic("duplicate module skill")}
  s.args=append([]string(nil),s.args...)
  r.skills[s.name]=s
 }
 return r
}
func (r *moduleRegistry) invoke(ctx context.Context,name string,args map[string]string)(object,bool){
 s,exists:=r.skills[name];if !exists{return nil,false}
 if action,ok:=args["action"];ok&&action!=name{return failure(errors.New("Несовпадение действия модуля")),true}
 allowed:=map[string]bool{}
 for _,a:=range s.args{allowed[a]=true}
 for k,v:=range args{
  if !allowed[k]||len(v)>4096||strings.ContainsRune(v,0){return failure(errors.New("Недопустимый параметр модуля")),true}
 }
 if ctx.Err()!=nil{return failure(errors.New("Команда отменена")),true}
 return s.run(ctx,args),true
}
func (r *moduleRegistry) capabilities()[]object{
 names:=make([]string,0,len(r.skills));for n:=range r.skills{names=append(names,n)};sort.Strings(names)
 out:=make([]object,0,len(names))
 for _,n:=range names{s:=r.skills[n];out=append(out,object{"name":n,"permission":s.permission})}
 return out
}
func workstationModules(s *workstationStore)*moduleRegistry{
 s.modulesOnce.Do(func(){s.modules=buildWorkstationModules(s)})
 return s.modules
}
func buildWorkstationModules(s *workstationStore)*moduleRegistry{
 action:=func(name,permission string,args []string)*moduleSkill{
  return &moduleSkill{name:name,permission:permission,args:append([]string{"action"},args...),run:func(ctx context.Context,a map[string]string)object{return s.legacyCommand(ctx,a)}}
 }
 return newModuleRegistry(
  *action("settings_accessibility","none",nil),*action("settings_automation","none",nil),
  *action("folder_open","files_on_request",[]string{"query"}),
  *action("file_search","files_on_request",[]string{"query","scope"}),
  *action("duplicates_scan","files_on_request",[]string{"scope"}),
  *action("settings_wifi","none",nil),*action("settings_bluetooth","none",nil),
  *action("settings_sound","none",nil),*action("settings_displays","none",nil),
  *action("screenshot","screen_capture",nil),*action("screenshot_reveal","files_on_request",nil),
  *action("archive_reveal","files_on_request",[]string{"query"}),
  *action("command_prepare","local_confirmation",nil),
 )
}
func moduleUIHash(page []byte)string{
 sum:=sha256.Sum256(page);return hex.EncodeToString(sum[:])
}
func moduleCapabilities(r *moduleRegistry,page []byte)object{
 ax,screen:=nativePermissionState()
 return ok(object{"modules_api":modulesAPI,"window_api":1,"window_center":true,"window_tile":true,"screen_scene":true,"window_tools":1,"screen_scene_press":true,"screen_discard":true,"screen_scene_adjust":true,"host_protocol":voiceHostProtocol,"ui_sha256":moduleUIHash(page),
  "permissions":object{"accessibility":ax,"screen_capture":screen,"automation":"unchecked","protected_folders":"unchecked"},
  "workstation":r.capabilities()})
}
