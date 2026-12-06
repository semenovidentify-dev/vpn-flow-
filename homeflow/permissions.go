package main
import (
 "context"
 "errors"
 "os/exec"
 "regexp"
 "runtime"
 "strings"
 "time"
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
  set r to value of attribute "AXRole"
  if r is "AXApplication" then return "ax_ok"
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
func permissionStatus(ctx context.Context,interactive bool)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 ax,screen:=nativePermissionState()
 items:=[]permissionItem{{"accessibility","Универсальный доступ Home Flow",ax,"Проверка непосредственно в процессе приложения"},{"screen","Запись экрана",screen,"Проверка непосредственно в процессе приложения"}}
 if !interactive{return permissionResult(items)}
 run:=func(script string)(string,error){c,cancel:=context.WithTimeout(ctx,6*time.Second);defer cancel();return macScript(c,script)}
 s,e:=run(axProbe)
 if e==nil&&s=="ax_ok"{items=append(items,permissionItem{"system_events","Управление интерфейсом через System Events","granted","Пробное чтение AXRole выполнено"})}else if e!=nil{
  state:="unknown";if strings.Contains(e.Error(),"(-1743)")||strings.Contains(e.Error(),"Универсальный доступ отклонён"){state="denied"}
  items=append(items,permissionItem{"system_events","Управление интерфейсом через System Events",state,e.Error()})
 }else{items=append(items,permissionItem{"system_events","Управление интерфейсом через System Events","unknown","Пробное чтение не подтверждено"})}
 s,e=run(chromeProbe)
 if e==nil&&strings.HasPrefix(s,"chrome_ok:"){
  items=append(items,permissionItem{"chrome","Автоматизация Chrome","granted",""})
  if s=="chrome_ok:0"{items=append(items,permissionItem{"chrome_js","JavaScript Chrome","unchecked","Нет открытого окна"})}else{
   s,e=run(chromeJSProbe)
   if e==nil&&s=="homeflow-ok"{items=append(items,permissionItem{"chrome_js","JavaScript Chrome","granted",""})}else{
    detail:="Пробный JavaScript не подтверждён";state:="unknown"
    if e!=nil{detail=e.Error();if strings.Contains(detail,"Chrome не разрешает JavaScript"){state="blocked"}}
    items=append(items,permissionItem{"chrome_js","JavaScript Chrome",state,detail})
   }
  }
 }else if e!=nil{state:="unknown";if strings.Contains(e.Error(),"(-1743)"){state="denied"};items=append(items,permissionItem{"chrome","Автоматизация Chrome",state,e.Error()})}else{items=append(items,permissionItem{"chrome","Автоматизация Chrome","unchecked","Chrome не запущен"})}
 // Put accessibility and working UI automation first; screen capture is optional.
 items=append(append([]permissionItem{items[0]},items[2:]...),items[1])
 return permissionResult(items)
}
func permissionSettings(ctx context.Context,pane string)error{
 return exec.CommandContext(ctx,"/usr/bin/open","x-apple.systempreferences:com.apple.preference.security?"+pane).Run()
}
func setupPermissions(ctx context.Context,kind string)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 if kind==""{
  ax,screen:=nativePermissionState()
  if ax!="granted"{kind="accessibility"}else if screen!="granted"{kind="screen"}else{kind="automation"}
 }
 switch kind{
 case "accessibility":
  state:=nativePermissionRequest(kind)
  if state!="granted"{_ = permissionSettings(ctx,"Privacy_Accessibility")}
  return ok(object{"status":state,"message":"Запрос универсального доступа вызван. Если macOS открыла настройки, включи Home Flow и вернись для проверки. Никаких сбросов."})
 case "screen":
  state:=nativePermissionRequest(kind)
  if state!="granted"{_ = permissionSettings(ctx,"Privacy_ScreenCapture")}
  return ok(object{"status":state,"message":"Запрос записи экрана вызван. Подтверди его в macOS; иногда нужен перезапуск приложения."})
 case "system_events","chrome","automation":
  r:=permissionStatus(ctx,true)
  if r["next"]=="system_events"||r["next"]=="chrome"{_ = permissionSettings(ctx,"Privacy_Automation")}
  return r
 case "chrome_js":
  return ok(object{"message":"Chrome → Вид → Разработчик → Разрешить JavaScript из событий Apple. Это отдельное разрешение Chrome."})
 default:return failure(errors.New("Неизвестный тип разрешения"))
 }
}
func openPermissionSettings(ctx context.Context)object{return setupPermissions(ctx,"accessibility")}
