package main
import (
 "context"
 "crypto/rand"
 "encoding/base64"
 "encoding/hex"
 "errors"
 "fmt"
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "strconv"
 "strings"
 "sync"
 "time"
 "unicode"
)
type screenControl struct {
 Index int `json:"index"`
 Label string `json:"label"`
 Role string `json:"role"`
}
type screenStore struct {
 mu sync.Mutex
 operationMu sync.Mutex // Serialize observation and action; do not queue stale requests.
 sceneLease *sceneLease
 snapshotID string
 app string
 pid string
 window string
 controls []screenControl
 expires time.Time
 proposalID string
 proposal screenControl
 imageID string
 image []byte
 imageUntil time.Time
}
func screenID()string{b:=make([]byte,16);if _,e:=rand.Read(b);e!=nil{return ""};return hex.EncodeToString(b)}
func screenClean(s string)string{
 return short(strings.TrimSpace(strings.Map(func(r rune)rune{if unicode.IsControl(r)||unicode.In(r,unicode.Cf,unicode.Zl,unicode.Zp){return ' '};return r},s)),160)
}
// Only named accessible controls; no values, message bodies, selected text or document contents.
const screenInspectScript=`on tidy(v)
 try
  set s to v as text
  if s is "missing value" then return ""
  set AppleScript's text item delimiters to {tab, return, linefeed}
  set parts to text items of s
  set AppleScript's text item delimiters to " "
  set s to parts as text
  set AppleScript's text item delimiters to ""
  if length of s > 160 then set s to text 1 thru 160 of s
  return s
 on error
  return ""
 end try
end tidy
on controlLabel(el)
 tell application "System Events"
  set s to ""
  try
   set s to my tidy(name of el)
  end try
  if s is "" then
   try
    set s to my tidy(description of el)
   end try
  end if
  if s is "" then
   try
    set s to my tidy(help of el)
   end try
  end if
  return s
 end tell
end controlLabel
tell application "System Events"
 set p to first application process whose frontmost is true
 set appName to my tidy(name of p)
 set procID to unix id of p as text
 tell p
  if (count of windows) is 0 then return "no_window"
  set w to front window
  set winName to my tidy(name of w)
  set rows to {appName & tab & procID & tab & winName & linefeed}
  set n to 0
  set checked to 0
  repeat with refItem in entire contents of w
   set checked to checked + 1
   if checked > 1500 or n >= 50 then exit repeat
   set el to contents of refItem
   try
    set r to role of el as text
    if r is in {"AXButton", "AXCheckBox", "AXRadioButton", "AXPopUpButton", "AXLink", "AXMenuButton"} then
     if enabled of el is true then
      set labelText to my controlLabel(el)
      if labelText is not "" then
       set n to n + 1
       set end of rows to (r & tab & labelText & linefeed)
      end if
     end if
    end if
   end try
  end repeat
  return rows as text
 end tell
end tell`
func parseScreenSnapshot(raw string)(string,string,string,[]screenControl,error){
 lines:=strings.Split(raw,"\n");if len(lines)==0{return "","","",nil,errors.New("Нет активного окна")}
 head:=strings.SplitN(lines[0],"\t",3)
 if len(head)!=3{return "","","",nil,errors.New("Не удалось прочитать доступные элементы окна")}
 pid,e:=strconv.Atoi(head[1]);if e!=nil||pid<=0{return "","","",nil,errors.New("Не удалось определить приложение")}
 app,window:=screenClean(head[0]),screenClean(head[2])
 if app==""{return "","","",nil,errors.New("Не удалось определить приложение")}
 controls:=[]screenControl{}
 for _,line:=range lines[1:]{
  fields:=strings.SplitN(line,"\t",2);if len(fields)!=2{continue}
  role,label:=fields[0],screenClean(fields[1])
  switch role{case "AXButton","AXCheckBox","AXRadioButton","AXPopUpButton","AXLink","AXMenuButton":default:continue}
  if label==""{continue};controls=append(controls,screenControl{Index:len(controls)+1,Role:role,Label:label});if len(controls)>=50{break}
 }
 return app,head[1],window,controls,nil
}
// Caller holds mu. A previous observation cannot authorize a new action.
func (s *screenStore) invalidateControlsLocked(){
 s.snapshotID="";s.app="";s.pid="";s.window="";s.controls=nil
 s.expires=time.Time{};s.proposalID="";s.proposal=screenControl{}
}
func (s *screenStore) invalidateControls(){
 s.mu.Lock();s.invalidateControlsLocked();lease:=s.detachSceneLeaseLocked();s.mu.Unlock()
 releaseSceneLease(lease)
}
func (s *screenStore) inspect(ctx context.Context)object{
 return s.inspectWith(ctx,nativeAXInspect)
}
func (s *screenStore) inspectWith(ctx context.Context,read func(context.Context)(string,string,string,[]screenControl,error))object{
 if !s.operationMu.TryLock(){return failure(errors.New("Другая операция с интерфейсом выполняется"))}
 defer s.operationMu.Unlock()
 if ctx.Err()!=nil{return failure(ctx.Err())}
 s.invalidateControls()
 app,pid,window,controls,e:=read(ctx);if e!=nil{return failure(e)}
 if ctx.Err()!=nil{return failure(ctx.Err())}
 id:=screenID();if id==""{return failure(errors.New("Не удалось создать снимок интерфейса"))}
 s.mu.Lock();s.snapshotID=id;s.app=app;s.pid=pid;s.window=window;s.controls=controls;s.expires=time.Now().Add(90*time.Second);s.proposalID="";s.mu.Unlock()
 return ok(object{"id":id,"app":app,"controls":controls,"note":"Нативный AX API, только доступные подписанные элементы активного окна (до 50), не содержимое экрана. Пустой список не означает отказ разрешения. Для нажатия требуется локальное подтверждение."})
}
func protectedScreenApp(app string)bool{
 a:=strings.ToLower(app)
 for _,x:=range []string{"terminal","iterm","system settings","system preferences","системные настройки","securityagent","loginwindow","keychain","password","пароли","home flow","homeflow","1password"}{if strings.Contains(a,x){return true}}
 return false
}
func protectedControl(label string)bool{
 l:=strings.ToLower(label)
 for _,x:=range []string{"delete","remove","send","submit","purchase","buy","pay","transfer","allow","authorize","approve","confirm","install","run command","sign out","log out","sign in","password","удал","отправ","оплат","купить","перевести","разреш","подтвер","установ","выполнить команд","выйти","войти","парол"}{if strings.Contains(l,x){return true}}
 return false
}
func (s *screenStore) prepare(id,value string)object{
 if !s.operationMu.TryLock(){return failure(errors.New("Другая операция с интерфейсом выполняется"))}
 defer s.operationMu.Unlock()
 s.mu.Lock();defer s.mu.Unlock()
 i,e:=strconv.Atoi(value)
 if e!=nil||id==""||id!=s.snapshotID||time.Now().After(s.expires)||i<1||i>len(s.controls){return failure(errors.New("Список элементов устарел; снова осмотри окно"))}
 c:=s.controls[i-1]
 if s.window==""||protectedScreenApp(s.app)||protectedScreenApp(s.window)||protectedControl(c.Label){return failure(errors.New("Это системное или чувствительное действие выполняется вручную"))}
 n:=0;for _,v:=range s.controls{if v.Role==c.Role&&v.Label==c.Label{n++}}
 if n!=1{return failure(errors.New("Несколько одинаковых элементов; не выбираю случайно"))}
 s.proposalID=screenID();if s.proposalID==""{return failure(errors.New("Не удалось подготовить действие"))}
 s.proposal=c
 return ok(object{"id":s.proposalID,"status":"confirmation_required","note":"Покажи локальный запрос подтверждения; действие ещё не выполнено"})
}
// Explicit revocation is exact-ID scoped. A late cancellation must never
// discard a newer preview or proposal. An action already dispatched cannot
// be undone by this endpoint.
func (s *screenStore) discard(id string)object{
 if id==""{return failure(errors.New("Нет идентификатора для отмены"))}
 s.mu.Lock()
 var lease *sceneLease
 discarded:=false
 if s.sceneLease!=nil&&s.sceneLease.id==id{
  lease=s.detachSceneLeaseLocked();discarded=true
 }
 if s.proposalID==id||s.snapshotID==id{s.invalidateControlsLocked();discarded=true}
 if s.imageID==id{s.imageID="";s.image=nil;s.imageUntil=time.Time{};discarded=true}
 s.mu.Unlock()
 releaseSceneLease(lease)
 if !discarded{return failure(errors.New("Снимок или действие уже недоступны; выполнение не отменено"))}
 return ok(object{"status":"discarded"})
}

func (s *screenStore) proposalView(id string)object{
 s.mu.Lock();defer s.mu.Unlock()
 if result,found:=s.sceneProposalViewLocked(id);found{return result}
 if id==""||id!=s.proposalID||time.Now().After(s.expires){return failure(errors.New("Действие устарело"))}
 return ok(object{"app":s.app,"window":s.window,"label":s.proposal.Label,"role":s.proposal.Role})
}
const screenPressScript=`on tidy(v)
 try
  set s to v as text
  if s is "missing value" then return ""
  set AppleScript's text item delimiters to {tab, return, linefeed}
  set parts to text items of s
  set AppleScript's text item delimiters to " "
  set s to parts as text
  set AppleScript's text item delimiters to ""
  if length of s > 160 then set s to text 1 thru 160 of s
  return s
 on error
  return ""
 end try
end tidy
on controlLabel(el)
 tell application "System Events"
  set s to ""
  try
   set s to my tidy(name of el)
  end try
  if s is "" then
   try
    set s to my tidy(description of el)
   end try
  end if
  if s is "" then
   try
    set s to my tidy(help of el)
   end try
  end if
  return s
 end tell
end controlLabel
on run argv
set expectedApp to item 1 of argv
set expectedPID to (item 2 of argv) as integer
set expectedWindow to item 3 of argv
set expectedRole to item 4 of argv
set expectedLabel to item 5 of argv
tell application "System Events"
 set candidates to every application process whose unix id is expectedPID
 if (count of candidates) is not 1 then return "app_changed"
 set p to item 1 of candidates
 if (my tidy(name of p)) is not expectedApp then return "app_changed"
 tell p
  if (count of windows) is 0 then return "window_changed"
  set w to front window
  if (my tidy(name of w)) is not expectedWindow then return "window_changed"
  set frontmost to true
  if frontmost is not true then return "focus_failed"
  if (my tidy(name of front window)) is not expectedWindow then return "window_changed"
  set hits to {}
  set checked to 0
  repeat with refItem in entire contents of front window
   set checked to checked + 1
   if checked > 1500 then return "too_many_controls"
   set el to contents of refItem
   try
    if (role of el as text) is expectedRole and enabled of el is true then
     if (my controlLabel(el)) is expectedLabel then set end of hits to el
    end if
   end try
  end repeat
  if (count of hits) is not 1 then return "ambiguous"
  if (my tidy(name of front window)) is not expectedWindow then return "window_changed"
  if frontmost is not true then return "focus_failed"
  set targetControl to item 1 of hits
  perform action "AXPress" of targetControl
  return "press_accepted"
 end tell
end tell
end run`
func (s *screenStore) press(ctx context.Context,id string)object{
 if s.isSceneProposal(id){return s.pressScene(ctx,id,s.observeAfterBoundPress)}
 return s.pressObserved(ctx,id,nativeAXPress,s.observeAfterPress)
}
func (s *screenStore) pressWith(ctx context.Context,id string,perform func(context.Context,string,string,string,string,string)(string,error))object{
 return s.pressObserved(ctx,id,perform,nil)
}
func (s *screenStore) pressObserved(ctx context.Context,id string,perform func(context.Context,string,string,string,string,string)(string,error),observe func(context.Context,string)object)object{
 if !s.operationMu.TryLock(){return failure(errors.New("Другая операция с интерфейсом выполняется"))}
 defer s.operationMu.Unlock()
 if ctx.Err()!=nil{return failure(ctx.Err())}
 s.mu.Lock()
 if id==""||id!=s.proposalID||time.Now().After(s.expires){s.mu.Unlock();return failure(errors.New("Действие устарело"))}
 app,pid,window,c:=s.app,s.pid,s.window,s.proposal;s.invalidateControlsLocked();lease:=s.detachSceneLeaseLocked();s.mu.Unlock()
 releaseSceneLease(lease)
 if ctx.Err()!=nil{return failure(ctx.Err())}
 if protectedScreenApp(app)||protectedScreenApp(window)||protectedControl(c.Label){return failure(errors.New("Действие только вручную"))}
 status,e:=perform(ctx,app,pid,window,c.Role,c.Label)
 if e!=nil{return failure(e)}
 if status!="press_accepted"{return failure(errors.New("Элемент изменился или недоступен ("+short(status,60)+"); повторно не нажимаю"))}
 return finishScreenPress(ctx,pid,observe)
}

func finishScreenPress(ctx context.Context,pid string,observe func(context.Context,string)object)object{
 return finishScreenAction(ctx,pid,observe,"press")
}
func finishScreenAction(ctx context.Context,pid string,observe func(context.Context,string)object,operation string)object{
 result:=object{"status":"press_accepted","note":"macOS приняла AXPress; результат действия не подтверждён. Старый список аннулирован; перед следующим действием снова осмотри окно.","verification":"unconfirmed"}
 result["operation"]=operation
 if operation!="press"{result["status"]="adjustment_accepted";result["note"]="macOS приняла изменение элемента на один шаг; достижение цели не подтверждено."}
 if observe!=nil&&ctx.Err()==nil{
  // Read only once, within the original operation gate and request budget.
  observationCtx,cancel:=context.WithTimeout(ctx,4*time.Second)
  after:=observe(observationCtx,pid)
  expired:=observationCtx.Err()!=nil
  cancel()
  if !expired&&after["ok"]==true&&after["status"]=="scene_observed"&&after["window_bound"]==true{
   semantic,valid:=after["semantic"].(object)
   if valid&&semantic["ok"]==true{
    result["post_observation"]=semantic
    result["verification"]="observed_not_confirmed"
    result["note"]="macOS приняла действие, получена новая структура окна. Цель действия ещё не подтверждена; старый список аннулирован."
   }
  }
 }
 return ok(result)
}
func (s *screenStore) capture(ctx context.Context)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 _,permission:=nativePermissionState();if permission!="granted"{return failure(errors.New("macOS не подтвердила доступ к экрану для текущего процесса. Снимок не создавался."))}
 dir,e:=os.MkdirTemp("","homeflow-screen-*");if e!=nil{return failure(errors.New("Не удалось подготовить снимок"))};defer os.RemoveAll(dir)
 path:=filepath.Join(dir,"screen.jpg")
 if e=exec.CommandContext(ctx,"/usr/sbin/screencapture","-x","-m","-t","jpg",path).Run();e!=nil{return failure(errors.New("Не удалось сделать снимок; проверь Запись экрана"))}
 if e=exec.CommandContext(ctx,"/usr/bin/sips","-Z","1600",path).Run();e!=nil{return failure(errors.New("Не удалось уменьшить снимок"))}
 st,e:=os.Stat(path);if e!=nil||st.Size()<100||st.Size()>2*1024*1024{return failure(errors.New("Снимок недоступен или слишком большой"))}
 b,e:=os.ReadFile(path);if e!=nil||len(b)<3||b[0]!=0xff||b[1]!=0xd8{return failure(errors.New("Снимок не подтверждён"))}
 id:=screenID();if id==""{return failure(errors.New("Не удалось подготовить снимок"))}
 s.mu.Lock();s.imageID=id;s.image=b;s.imageUntil=time.Now().Add(2*time.Minute);s.mu.Unlock()
 time.AfterFunc(2*time.Minute,func(){s.mu.Lock();defer s.mu.Unlock();if s.imageID==id{s.image=nil;s.imageID=""}})
 return ok(object{"id":id,"status":"preview_ready","note":"Снимок только локально. Пользователь должен увидеть его и явно разрешить отправку в Gemini."})
}
func (s *screenStore) imagePreview(id string,consume bool)object{
 s.mu.Lock();defer s.mu.Unlock()
 if id==""||id!=s.imageID||time.Now().After(s.imageUntil)||len(s.image)==0{return failure(errors.New("Снимок устарел"))}
 data:=base64.StdEncoding.EncodeToString(s.image)
 if consume{s.image=nil;s.imageID=""}
 return ok(object{"data":data,"mime":"image/jpeg"})
}
func (s *screenStore) command(ctx context.Context,a map[string]string)object{
 switch a["action"]{
 case "inspect":return s.inspect(ctx)
 case "prepare_press":return s.prepare(a["id"],a["value"])
 case "capture":return s.capture(ctx)
 case "scene":return s.scene(ctx,false)
 case "scene_capture":return s.scene(ctx,true)
 case "scene_select":return s.selectScene(ctx,a["id"],a["value"])
 case "scene_prepare":return s.prepareScene(ctx,a["id"],a["value"])
 case "scene_adjust":return s.prepareSceneAdjust(ctx,a["id"],a["value"],a["target"])
 default:return failure(fmt.Errorf("Доступны inspect, prepare_press, capture, scene, scene_capture, scene_select, scene_prepare, scene_adjust"))
 }
}
