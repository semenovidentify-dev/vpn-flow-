package main
import (
 "context"
 "encoding/json"
 "fmt"
 "net/http"
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "strings"
 "sync"
 "time"
)
const homeFlowVersion="24"
var homeFlowBuildID="24.1-audit.10"
type diagnosticSession struct{
 mu sync.Mutex
 id string
 until time.Time
 ready,pressed bool
}
func (d *diagnosticSession) begin()string{
 d.mu.Lock();defer d.mu.Unlock()
 d.id=screenID();d.until=time.Now().Add(2*time.Minute);d.ready=false;d.pressed=false;return d.id
}
func (d *diagnosticSession) valid(id string)bool{return id!=""&&id==d.id&&time.Now().Before(d.until)}
func (d *diagnosticSession) mark(id,event string)bool{
 d.mu.Lock();defer d.mu.Unlock()
 if !d.valid(id){return false}
 switch event{case "ready":d.ready=true;case "press":if !d.ready{return false};d.pressed=true;default:return false};return true
}
func (d *diagnosticSession) status(id string)(bool,bool){
 d.mu.Lock();defer d.mu.Unlock()
 if !d.valid(id){return false,false};return d.ready,d.pressed
}
func (d *diagnosticSession) page(w http.ResponseWriter,r *http.Request){
 id:=r.URL.Query().Get("id");d.mu.Lock();valid:=d.valid(id);d.mu.Unlock()
 if !valid{http.Error(w,"Test expired",404);return}
 w.Header().Set("Content-Type","text/html; charset=utf-8")
 encoded,_:=json.Marshal(id)
 fmt.Fprintf(w,`<!doctype html><html lang="ru"><meta charset="utf-8"><title>Home Flow Lab %s</title><style>body{font:18px -apple-system,sans-serif;background:#f4f3f1;color:#242424;padding:40px}button{padding:18px;background:#ff563f;color:white;border:0;border-radius:14px;font:inherit}</style><h1>Home Flow · Тестовая среда</h1><p>Это безопасная тестовая страница. Никаких изменений в твоих приложениях.</p><button id="test">Home Flow Test Button</button><p id="result">Ожидание нажатия</p><p>После проверки вернись к основной вкладке Home Flow.</p><script>const id=%s;const signal=event=>fetch('/diagnostic_event',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,event})});document.getElementById('test').onclick=()=>{document.getElementById('result').textContent='Нажатие выполнено';signal('press')};signal('ready');</script></html>`,id,encoded)
}
func (d *diagnosticSession) event(w http.ResponseWriter,r *http.Request,host string){
 if r.Method!="POST"||r.Header.Get("Origin")!="http://"+host{http.Error(w,"Forbidden",403);return}
 var v struct{ID string `json:"id"`;Event string `json:"event"`}
 dec:=json.NewDecoder(http.MaxBytesReader(w,r.Body,1024));dec.DisallowUnknownFields()
 if dec.Decode(&v)!=nil||!d.mark(v.ID,v.Event){http.Error(w,"Invalid test",400);return}
 w.WriteHeader(204)
}
func diagnosticRow(name,state,detail string)object{return object{"name":name,"state":state,"detail":detail}}
func diagnosticIdentity()object{
 exe,e:=os.Executable();if e!=nil{exe="unknown"}
 path:=filepath.Clean(filepath.Join(filepath.Dir(exe),"../.."))
 id:=ok(object{"version":homeFlowVersion,"app_version":"24.1","build_id":homeFlowBuildID,"host_protocol":voiceHostProtocol,"pid":os.Getpid(),"path":path,"architecture":runtime.GOARCH,"signature":"Хост AppKit · разрешения проверяются непосредственно в процессе"})
 for k,v:=range nativeApplicationIdentity(){id[k]=v}
 // Report the exact guard used by permission requests, not a second
 // approximation of app identity. This is read-only and has no TCC prompts.
 _,targetErr:=permissionTargetBundlePath()
 id["permission_target_ok"]=targetErr==nil
 if targetErr!=nil{id["permission_target_error"]=targetErr.Error()}
 return id
}
const diagnosticChromeScript=`on run argv
set expectedURL to item 1 of argv
tell application "Google Chrome"
 repeat with w in windows
  repeat with t in tabs of w
   if URL of t is expectedURL then
    return execute t javascript "document.getElementById('test')?.textContent === 'Home Flow Test Button' ? 'lab_ok' : 'lab_missing'"
   end if
  end repeat
 end repeat
end tell
return "lab_missing"
end run`
const diagnosticAXScript=`on run argv
set expectedTitle to item 1 of argv
tell application "System Events"
 if not (exists application process "Google Chrome") then return "chrome_missing"
 tell application process "Google Chrome"
  if frontmost is not true then return "window_not_active"
  if (count of windows) is 0 then return "window_missing"
  set w to front window
  if (name of w as text) does not contain expectedTitle then return "window_changed"
  set hits to {}
  repeat with refItem in entire contents of w
   set el to contents of refItem
   try
    if role of el is "AXButton" and enabled of el is true then
     if (name of el as text) is "Home Flow Test Button" then set end of hits to el
    end if
   end try
  end repeat
  if (count of hits) is not 1 then return "button_missing_or_ambiguous"
  if frontmost is not true or (name of front window as text) does not contain expectedTitle then return "window_changed"
  set targetButton to item 1 of hits
  perform action "AXPress" of targetButton
  return "press_accepted"
 end tell
end tell
end run`
func (d *diagnosticSession) run(ctx context.Context,host string)object{
 if runtime.GOOS!="darwin"{return failure(fmt.Errorf("Требуется macOS"))}
 id:=d.begin();if id==""{return failure(fmt.Errorf("Не удалось создать тест"))}
 target:="http://"+host+"/diagnostic?id="+id
 rows:=[]object{}
 axState,_:=nativePermissionState()
 rows=append(rows,diagnosticRow("Разрешение AX в текущем процессе",map[bool]string{true:"pass",false:"fail"}[axState=="granted"],axState))
 if axState!="granted"{return ok(object{"rows":append(rows,diagnosticRow("Проверка нажатия","skipped","macOS не подтверждает доступ; Chrome и AppleScript не запускаются"))})}
 if e:=exec.CommandContext(ctx,"/usr/bin/open","-a","Google Chrome",target).Run();e!=nil{return failure(fmt.Errorf("Не удалось открыть тестовую страницу Chrome"))}
 wait:=func(pressed bool)bool{
  deadline:=time.Now().Add(4*time.Second)
  for time.Now().Before(deadline)&&ctx.Err()==nil{
   a,b:=d.status(id);if (!pressed&&a)||(pressed&&b){return true}
   select{case <-ctx.Done():return false;case <-time.After(100*time.Millisecond):}
  };return false
 }
 if !wait(false){return ok(object{"rows":append(rows,diagnosticRow("Тестовая страница","fail","Страница не загрузилась; остальные проверки не выполнены"))})}
 rows=append(rows,diagnosticRow("Тестовая страница","pass","Локальный Chrome ответил"))
 var out string
 var e error
 axCtx,cancel:=context.WithTimeout(ctx,14*time.Second)
 app,pid,window,hits,axErr:=nativeAXLabFind(axCtx,"Home Flow Lab "+id)
 // Chrome can expose the test page before its accessibility tree is ready.
 // A bounded second probe only when the complete first traversal found no match.
 if axErr==nil&&hits==0&&axCtx.Err()==nil{
  select{case <-axCtx.Done():case <-time.After(300*time.Millisecond):app,pid,window,hits,axErr=nativeAXLabFind(axCtx,"Home Flow Lab "+id)}
 }
 cancel()
 if axErr!=nil{
  rows=append(rows,diagnosticRow("Нативный AX: чтение","fail",axErr.Error()))

 }else if !strings.Contains(window,"Home Flow Lab "+id){rows=append(rows,diagnosticRow("Нативный AX: чтение","fail","Тестовое окно не активно; вернись к тестовой странице и повтори"))}else{
  if hits!=1{rows=append(rows,diagnosticRow("Нативный AX: чтение","fail",fmt.Sprintf("Точное число совпадений: %d. Это не ошибка разрешения. Если 0, дерево Chrome ещё не содержит тестовую кнопку; если больше 1, нажатие отменено.",hits)))}else{
   rows=append(rows,diagnosticRow("Нативный AX: чтение","pass","Тестовая кнопка найдена"))
   if _,already:=d.status(id);already{return ok(object{"rows":append(rows,diagnosticRow("Нативный AX: нажатие","fail","Тестовая кнопка уже нажата; повтори тест, не нажимая её вручную"))})}
   pressCtx,done:=context.WithTimeout(ctx,10*time.Second)
   out,e=nativeAXLabPress(pressCtx,app,pid,window);done()
   if e==nil&&out=="press_accepted"&&wait(true){rows=append(rows,diagnosticRow("Нативный AX: нажатие","pass","Тестовая кнопка получила событие"))}else{detail:=out;if e!=nil{detail=e.Error()};if detail=="press_accepted"{detail="AXPress принят, но событие не подтверждено"};rows=append(rows,diagnosticRow("Нативный AX: нажатие","fail",detail))}
  }
 }
 return ok(object{"rows":rows})
}
func diagnosticScreen(ctx context.Context)object{
 if runtime.GOOS!="darwin"{return failure(fmt.Errorf("Требуется macOS"))}
 _,state:=nativePermissionState()
 if state!="granted"{return ok(object{"rows":[]object{diagnosticRow("Запись экрана","fail","Нативная проверка не подтвердила разрешение: "+state)}})}
 dir,e:=os.MkdirTemp("","homeflow-lab-*");if e!=nil{return failure(fmt.Errorf("Не удалось создать временную папку"))};defer os.RemoveAll(dir)
 path:=filepath.Join(dir,"test.jpg")
 if e=exec.CommandContext(ctx,"/usr/sbin/screencapture","-x","-m","-t","jpg",path).Run();e!=nil{return ok(object{"rows":[]object{diagnosticRow("Запись экрана","fail","screencapture завершился ошибкой")}})}
 b,e:=os.ReadFile(path)
 if e!=nil||len(b)<100||b[0]!=255||b[1]!=216{return ok(object{"rows":[]object{diagnosticRow("Запись экрана","fail","JPEG не подтверждён")}})}
 return ok(object{"rows":[]object{diagnosticRow("Запись экрана","pass","JPEG создан, проверен и удалён; содержимое не отправлено. Корректность изображения визуально не проверена")}})
}
func diagnosticText(r object)string{
 var lines []string
 if rows,ok:=r["rows"].([]object);ok{for _,v:=range rows{lines=append(lines,fmt.Sprint(v["name"],": ",v["state"]," · ",v["detail"]))}}
 return strings.Join(lines,"\n")
}

func diagnosticTCC(ctx context.Context)object{
 if runtime.GOOS!="darwin"{return failure(fmt.Errorf("Требуется macOS"))}
 ax,screen:=nativePermissionState()
 result:=ok(object{"identity":diagnosticIdentity(),"signature":nativeCodeIdentity(),"ax":ax,"screen":screen,"finder":nativeFinderProbe()})
 osCtx,cancel:=context.WithTimeout(ctx,2*time.Second)
 version,e:=exec.CommandContext(osCtx,"/usr/bin/sw_vers").Output();cancel()
 if e==nil{result["macos"]=strings.TrimSpace(string(version))}
 // Only report bounded, redacted metadata for explicitly matching Home Flow
 // TCC events. Never return raw event messages or other app names/paths.
 logCtx,done:=context.WithTimeout(ctx,8*time.Second);defer done()
 predicate:="subsystem == \"com.apple.TCC\" AND (eventMessage CONTAINS[c] \"media.semenov.homeflow\" OR eventMessage CONTAINS[c] \"/Home Flow.app/Contents/MacOS/HomeFlow\")"
 raw,e:=exec.CommandContext(logCtx,"/usr/bin/log","show","--last","2m","--info","--debug","--style","compact","--predicate",predicate).Output()
 if e!=nil{result["tcc_status"]="Журнал недоступен или истекло время ожидания";return result}
 events:=[]object{}
 for _,line:=range strings.Split(string(raw),"\n"){
  low:=strings.ToLower(line)
  if !strings.Contains(low,"media.semenov.homeflow")&&!strings.Contains(low,"/home flow.app/contents/macos/homeflow"){continue}
  service:="unknown"
  switch{case strings.Contains(low,"kTCCServiceAccessibility")||strings.Contains(low,"ktccserviceaccessibility"):service="Accessibility";case strings.Contains(low,"ktccservicescreencapture"):service="ScreenCapture";case strings.Contains(low,"ktccserviceappleevents"):service="AppleEvents"}
  kind:="event"
  if strings.Contains(low,"attributionchain"){kind="AttributionChain"}
  // Explicit markers only. A matching line is not itself a TCC grant/denial.
  roles:=[]string{}
  for _,role:=range []string{"accessing","requesting","responsible"}{
   if i:=strings.Index(low,role+"={");i>=0{
    part:=low[i:];if j:=strings.Index(part,"}");j>=0{part=part[:j]}
    if strings.Contains(part,"media.semenov.homeflow")||strings.Contains(part,"/home flow.app/contents/macos/homeflow"){roles=append(roles,role)}
   }
  }
  events=append(events,object{"kind":kind,"service":service,"homeflow_roles":roles})
  if len(events)>40{events=events[1:]}
 }
 result["tcc_events"]=events
 if len(events)==0{result["tcc_status"]="Совпадающих записей за 2 минуты нет; это не подтверждает разрешение или отказ"}else{result["tcc_status"]="Найдены записи Home Flow; исходные сообщения не включены в отчёт"}
 return result
}



