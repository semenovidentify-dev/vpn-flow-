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
func permissionStatus(ctx context.Context,interactive bool)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 ax,screen:=nativePermissionState()
 items:=[]permissionItem{{"accessibility","Универсальный доступ Home Flow",ax,"Проверка непосредственно в процессе приложения"},{"screen","Запись экрана",screen,"Проверка непосредственно в процессе приложения"}}
 if !interactive{return permissionResult(items)}
 run:=func(script string)(string,error){c,cancel:=context.WithTimeout(ctx,6*time.Second);defer cancel();return macScript(c,script)}
 s,e:=run(axProbe)
 if e==nil&&s=="ax_ok"{items=append(items,permissionItem{"system_events","Управление интерфейсом через System Events","granted","Пробное чтение списка окон выполнено"})}else if e!=nil{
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

func copyInstalledAppPath(ctx context.Context)bool{
 exe,e:=os.Executable();if e!=nil{return false}
 path:=filepath.Clean(filepath.Join(filepath.Dir(exe),"../.."))
 if filepath.Ext(path)!=".app"{return false}
 c:=exec.CommandContext(ctx,"/usr/bin/pbcopy");c.Stdin=strings.NewReader(path);return c.Run()==nil
}
func permissionVerify(ctx context.Context,kind string)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 ax,screen:=nativePermissionState()
 result:=func(status,message string)object{return ok(object{"status":status,"message":message})}
 switch kind{
 case "accessibility":if ax=="granted"{return result("granted","Универсальный доступ подтверждён для запущенного приложения")};return result("pending","Универсальный доступ пока не подтверждён")
 case "screen":if screen=="granted"{return result("granted","Запись экрана подтверждена")};return result("pending","Запись экрана пока не подтверждена")
 case "system_events":
  s,e:=macScript(ctx,axProbe);if e==nil&&s=="ax_ok"{return result("granted","Пробное чтение интерфейса выполнено")};if e!=nil{return result("pending",e.Error())};return result("pending","Проверка System Events не подтверждена")
 case "chrome_js":
  s,e:=macScript(ctx,chromeProbe);if e!=nil{return result("pending",e.Error())};if !strings.HasPrefix(s,"chrome_ok:")||s=="chrome_ok:0"{return result("pending","Открой окно Chrome")}
  s,e=macScript(ctx,chromeJSProbe);if e==nil&&s=="homeflow-ok"{return result("granted","Управление Chrome работает")};if e!=nil{return result("pending",e.Error())};return result("pending","Проверка Chrome не подтверждена")
 default:return failure(errors.New("Неизвестный шаг"))
 }
}
func permissionStep(ctx context.Context,kind string)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 ax,screen:=nativePermissionState()
 call:=func(script string)(string,error){c,cancel:=context.WithTimeout(ctx,7*time.Second);defer cancel();return macScript(c,script)}
 result:=func(status,message string)object{return ok(object{"status":status,"message":message})}
 switch kind{
 case "accessibility":
  if ax=="granted"{return result("granted","Доступ подтверждён для запущенного процесса")}
  state:=nativePermissionRequest(kind)
  if state=="granted"{return result("granted","Доступ подтверждён")}
  copied:=copyInstalledAppPath(ctx);e:=permissionSettings(ctx,"Privacy_Accessibility");if e!=nil{return failure(e)}
  if !copied{return result("requested","Включи Home Flow для текущего приложения в ~/Applications. Не удалось скопировать путь автоматически.")}
  return result("requested","Включи Home Flow для ~/Applications/Home Flow.app. Если запись включена, но доступ не подтверждается, выключи и снова включи именно эту запись или добавь текущий файл. Затем вернись и продолжи.")
 case "system_events":
  s,e:=call(axProbe);if e==nil&&s=="ax_ok"{return result("granted","Пробное чтение списка окон выполнено")}
  if e!=nil&&strings.Contains(e.Error(),"(-1743)"){_ = permissionSettings(ctx,"Privacy_Automation");return result("requested",e.Error()+". Включи System Events.")}
  if e!=nil{return result("unknown",e.Error()+"; причина не подтверждена, переходи к следующей проверке.")}
  return result("unknown","System Events не подтвердил пробное чтение: "+s)
 case "chrome_js":
  s,e:=call(chromeProbe);if e!=nil{if strings.Contains(e.Error(),"(-1743)"){_ = permissionSettings(ctx,"Privacy_Automation")};return result("unknown",e.Error())}
  if !strings.HasPrefix(s,"chrome_ok:")||s=="chrome_ok:0"{return result("unknown","Открой окно Chrome")}
  s,e=call(chromeJSProbe);if e==nil&&s=="homeflow-ok"{return result("granted","JavaScript работает")}
  if e!=nil{return result("unknown",e.Error()+". Проверь Chrome → Вид → Разработчик → Разрешить JavaScript из событий Apple.")}
  return result("unknown","JavaScript не подтверждён")
 case "screen":
  if screen=="granted"{return result("granted","Запись экрана разрешена")}
  state:=nativePermissionRequest(kind);if state=="granted"{return result("granted","Запись экрана разрешена")}
  copied:=copyInstalledAppPath(ctx);if e:=permissionSettings(ctx,"Privacy_ScreenCapture");e!=nil{return failure(e)}
  if !copied{return result("requested","Включи Home Flow в Записи экрана. Не удалось скопировать путь автоматически.")}
  return result("requested","Включи Home Flow в Записи экрана. macOS может попросить перезапустить приложение.")
 default:return failure(errors.New("Неизвестный шаг"))
 }
}
