package main
import (
 "context"
 "errors"
 "os/exec"
 "regexp"
 "runtime"
 "os"
 "path/filepath"
 "strings"
)
var appleErrorCode=regexp.MustCompile(`\((-?\d+)\)`)
func macDiagnostic(ctxErr error,raw string)error{
 if ctxErr!=nil{return errors.New("macOS не ответила вовремя. Возможно, открыто окно подтверждения; причина не установлена")}
 lower:=strings.ToLower(raw)
 switch {
 case strings.Contains(raw,"-1743"):return errors.New("macOS отклонила Автоматизацию (-1743). Нужен доступ к приложению, которым управляет Home Flow")
 case strings.Contains(raw,"-25211")||strings.Contains(lower,"assistive access")||strings.Contains(lower,"not allowed to send keystrokes")||strings.Contains(lower,"not authorized to send keystrokes"):return errors.New("Универсальный доступ отклонён macOS. Нажми «Настроить доступ» в Home Flow")
 case strings.Contains(raw,"-1712"):return errors.New("Приложение не ответило вовремя (-1712)")
 case strings.Contains(raw,"-1728"):return errors.New("Элемент или объект не найден (-1728); это не обязательно проблема разрешений")
 case strings.Contains(raw,"-1708"):return errors.New("Приложение не поддерживает эту команду (-1708)")
 case strings.Contains(lower,"javascript from apple events")||strings.Contains(lower,"javascript through apple events"):return errors.New("Chrome не разрешает JavaScript из событий Apple. Включи пункт в меню Вид → Разработчик")
 case strings.Contains(raw,"-2741")||strings.Contains(raw,"-2740")||strings.Contains(raw,"-2753"):return errors.New("Ошибка AppleScript в Home Flow. Это ошибка реализации, не разрешения")
 }
 if m:=appleErrorCode.FindStringSubmatch(raw);len(m)>1{return errors.New("AppleScript вернул код "+m[1]+". Причина не подтверждена")}
 return errors.New("AppleScript не подтвердил действие. Причина не установлена")
}
const axProbe=`tell application "System Events"
 if not (exists application process "Finder") then return "no_finder"
 tell application process "Finder"
  set n to count of windows
  if n >= 0 then return "ax_ok"
 end tell
end tell
return "ax_unconfirmed"`
const chromeProbe=`if application "Google Chrome" is not running then return "not_running"
tell application "Google Chrome"
 return "chrome_ok:" & (count of windows as text)
end tell`
const chromeJSProbe=`tell application "Google Chrome"
 if (count of windows) is 0 then return "no_window"
 return execute active tab of front window javascript "'homeflow-ok'"
end tell`
type permissionItem struct{
 ID string `json:"id"`
 Name string `json:"name"`
 State string `json:"state"`
 Detail string `json:"detail"`
}
func permissionWord(state string)string{
 switch state{case "granted":return "разрешено";case "denied":return "не разрешено";case "blocked":return "заблокировано";case "unchecked":return "не проверено";default:return "не подтверждено"}
}
func permissionResult(items []permissionItem)object{
 lines:=[]string{};next:=""
 for _,v:=range items{
  line:=v.Name+": "+permissionWord(v.State);if v.Detail!=""{line+=" · "+v.Detail};lines=append(lines,line)
  if next==""&&(v.State=="denied"||v.State=="blocked"){next=v.ID}
 }
 return ok(object{"items":items,"next":next,"message":strings.Join(lines,"\n")})
}
// Status is read-only. No Apple Events, prompts or opening panes, even
// through legacy routes. Automation is tested only by a specific user action.
func permissionStatus(ctx context.Context,interactive bool)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 ax,screen:=nativePermissionState()
 return permissionResult([]permissionItem{
  {"accessibility","Универсальный доступ",ax,"Проверка текущего процесса"},
  {"screen","Запись экрана",screen,"Проверка текущего процесса"},
  {"chrome","Управление Chrome","unchecked","Проверяется отдельно"},
  {"system_events","Управление приложениями","unchecked","Проверяется отдельно"},
 })
}
func permissionSettings(ctx context.Context,pane string)error{
 switch pane{case "Privacy_Accessibility","Privacy_ScreenCapture","Privacy_Automation":default:return errors.New("Неизвестный раздел")}
 return exec.CommandContext(ctx,"/usr/bin/open","x-apple.systempreferences:com.apple.preference.security?"+pane).Run()
}
func runningBundlePath()(string,error){
 exe,e:=os.Executable();if e!=nil{return "",e}
 path:=filepath.Clean(filepath.Join(filepath.Dir(exe),"../.."))
 if filepath.Ext(path)!=".app"{return "",errors.New("Home Flow запущен не из приложения")}
 if _,e=os.Stat(filepath.Join(path,"Contents","Info.plist"));e!=nil{return "",e}
 return path,nil
}
// A permission entry must refer to the real, permanently installed
// running bundle, not a copy in Downloads or AppTranslocation.
func validatePermissionBundleIdentity(identity object,exeBundle,home string)error{
 path,valid:=identity["bundle_path"].(string)
 reason:=""
 switch {
 case identity["appkit_ready"]!=true:reason="AppKit ещё не готов"
 case identity["bundle_id"]!="media.semenov.homeflow":reason="не совпадает идентификатор пакета"
 case identity["running_bundle_id"]!="media.semenov.homeflow":reason="LaunchServices не подтвердил идентификатор процесса"
 case !valid||!filepath.IsAbs(path)||filepath.Clean(path)!=path:reason="не подтверждён путь пакета"
 case strings.Contains(path,"/AppTranslocation/"):reason="запуск из временной копии AppTranslocation"
 case path!=exeBundle:reason="путь пакета и путь исполняемого файла различаются"
 }
 if reason!=""{return errors.New("Не подтверждена идентичность запущенного Home Flow: "+reason)}
 if path!=filepath.Join(home,"Applications","Home Flow.app")&&path!="/Applications/Home Flow.app"{
  return errors.New("Home Flow запущен не из постоянной папки Applications")
 }
 return nil
}
func permissionTargetBundlePath()(string,error){
 path,e:=runningBundlePath();if e!=nil{return "",e}
 home,e:=os.UserHomeDir();if e!=nil{return "",e}
 if e=validatePermissionBundleIdentity(nativePermissionBundleIdentity(),path,home);e!=nil{return "",e}
 resolved,e:=filepath.EvalSymlinks(path)
 if e!=nil||resolved!=path{return "",errors.New("Путь Home Flow не подтверждён: символическая ссылка или отсутствующий пакет")}
 return path,nil
}
func copyInstalledAppPath(ctx context.Context)bool{
 path,e:=permissionTargetBundlePath();if e!=nil||ctx.Err()!=nil{return false}
 c:=exec.CommandContext(ctx,"/usr/bin/pbcopy");c.Stdin=strings.NewReader(path);return c.Run()==nil
}
type permissionActions struct{
 state func()(string,string)
 copyPath func(context.Context)bool
 open func(context.Context,string)error
 probe func(context.Context,string)(string,error)
}
func permissionDependencies()permissionActions{
 return permissionActions{nativePermissionState,copyInstalledAppPath,permissionSettings,func(ctx context.Context,s string)(string,error){return macScript(ctx,s)}}
}
// A single explicit action may open one settings pane OR send one target's
// Apple Event. Never request a native prompt and open a settings pane together.
func permissionStepWith(ctx context.Context,kind string,a permissionActions)object{
 if ctx.Err()!=nil{return failure(ctx.Err())}
 result:=func(status,message string)object{return ok(object{"status":status,"message":message})}
 switch kind{
 case "accessibility","screen":
  ax,screen:=a.state()
  state,pane,title:=ax,"Privacy_Accessibility","Универсальный доступ"
  if kind=="screen"{state,pane,title=screen,"Privacy_ScreenCapture","Запись экрана"}
  if state=="granted"{return result("granted",title+": разрешено")}
  copied:=a.copyPath(ctx)
  if ctx.Err()!=nil{return failure(ctx.Err())}
  if e:=a.open(ctx,pane);e!=nil{return failure(e)}
  message:="Включи Home Flow в открытом разделе macOS. Если Home Flow отсутствует, нажми «+» и выбери приложение в папке ~/Applications."
  if copied{message="Включи Home Flow в открытом разделе. Если его нет, нажми «+», затем ⌘⇧G и ⌘V. Путь действующего приложения уже скопирован."}
  message+=" Если переключатель уже включён, а Home Flow сообщает об отказе, удали только старую запись Home Flow кнопкой «−» и добавь действующее приложение заново: после обновления подпись могла измениться."
  if kind=="screen"{message+=" Если macOS предложит завершить приложение, согласись и запусти Home Flow снова."}
  return result("requested",message)
 case "automation_settings":
  if e:=a.open(ctx,"Privacy_Automation");e!=nil{return failure(e)}
  return result("requested","В открытом разделе Автоматизация включи необходимые приложения у Home Flow. Если записи ещё нет, сначала нажми соответствующую кнопку проверки.")
 case "system_events":
  s,e:=a.probe(ctx,axProbe)
  if e!=nil{return result("pending",e.Error())}
  if s=="ax_ok"{return result("granted","System Events отвечает")}
  return result("unknown","System Events не подтвердил чтение окон")
 case "chrome","chrome_js":
  // Only one Apple Event target. The second query is issued only when
  // Chrome has already answered the first one successfully.
  s,e:=a.probe(ctx,chromeProbe)
  if e!=nil{return result("pending",e.Error())}
  if !strings.HasPrefix(s,"chrome_ok:")||s=="chrome_ok:0"{return result("pending","Открой окно Chrome и повтори")}
  s,e=a.probe(ctx,chromeJSProbe)
  if e!=nil{return result("pending",e.Error())}
  if s=="homeflow-ok"{return result("granted","Управление Chrome работает")}
  return result("unknown","Chrome не подтвердил JavaScript. Проверь меню Вид → Разработчик.")
 default:return failure(errors.New("Неизвестный тип разрешения"))
 }
}
// Opening a fixed System Settings pane is not a permission grant.
// Keep it available when identity is unavailable. Never copy a path or
// send an Apple Event on behalf of an unverified process.
func permissionStepWithIdentity(ctx context.Context,kind string,a permissionActions,validate func()error)object{
 if ctx.Err()!=nil{return failure(ctx.Err())}
 pane:=""
 switch kind{
 case "accessibility":pane="Privacy_Accessibility"
 case "screen":pane="Privacy_ScreenCapture"
 case "automation_settings":pane="Privacy_Automation"
 case "system_events","chrome","chrome_js":
 default:return failure(errors.New("Неизвестный тип разрешения"))
 }
 if e:=validate();e!=nil{
  if pane==""{return failure(e)}
  if ctx.Err()!=nil{return failure(ctx.Err())}
  if err:=a.open(ctx,pane);err!=nil{return failure(err)}
  return ok(object{"status":"settings_opened","message":"Настройки macOS открыты. "+e.Error()+". Не добавляй временную копию приложения; открой установленный Home Flow из Applications."})
 }
 return permissionStepWith(ctx,kind,a)
}
func permissionStep(ctx context.Context,kind string)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 // Explicit pane buttons also work after a grant. Only fixed Settings URLs are allowed.
 if kind=="open_accessibility" || kind=="open_screen" {
  pane:="Privacy_Accessibility"
  if kind=="open_screen"{pane="Privacy_ScreenCapture"}
  if err:=permissionSettings(ctx,pane);err!=nil{return failure(err)}
  return ok(object{"status":"settings_opened","message":"Настройки macOS открыты. После изменения вернись в Home Flow."})
 }
 return permissionStepWithIdentity(ctx,kind,permissionDependencies(),func()error{_,e:=permissionTargetBundlePath();return e})
}
func setupPermissions(ctx context.Context,kind string)object{
 if kind==""{
  ax,screen:=nativePermissionState()
  if ax!="granted"{kind="accessibility"}else if screen!="granted"{kind="screen"}else{kind="automation_settings"}
 }
 if kind=="automation"{kind="automation_settings"}
 return permissionStep(ctx,kind)
}
func openPermissionSettings(ctx context.Context)object{return permissionStep(ctx,"accessibility")}
func permissionVerify(ctx context.Context,kind string)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 ax,screen:=nativePermissionState()
 state:="unknown"
 switch kind{case "accessibility":state=ax;case "screen":state=screen;case "chrome","chrome_js","system_events":return ok(object{"status":"unchecked","message":"Для проверки нажми отдельную кнопку приложения"});default:return failure(errors.New("Неизвестное разрешение"))}
 return ok(object{"status":state,"message":permissionWord(state)})
}


