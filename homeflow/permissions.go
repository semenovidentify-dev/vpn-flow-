package main
import (
 "context"
 "errors"
 "os/exec"
 "regexp"
 "runtime"
 "strings"
)
var appleErrorCode=regexp.MustCompile(`\((-?\d+)\)`)
func macDiagnostic(ctxErr error,raw string)error{
 if ctxErr!=nil{return errors.New("macOS не ответила вовремя; проверь, нет ли открытого запроса разрешения")}
 switch {
 case strings.Contains(raw,"-1743"):return errors.New("macOS отклонила Автоматизацию (-1743). Открой проверку разрешений Home Flow")
 case strings.Contains(raw,"-25211")||strings.Contains(strings.ToLower(raw),"assistive access"):return errors.New("Недоступен Универсальный доступ. Добавь Home Flow в разрешения")
 case strings.Contains(raw,"-1712"):return errors.New("Приложение не ответило вовремя (-1712)")
 case strings.Contains(raw,"-1728"):return errors.New("Элемент или объект не найден (-1728); это не обязательно проблема разрешений")
 case strings.Contains(raw,"-1708"):return errors.New("Приложение не поддерживает эту команду (-1708)")
 }
 if m:=appleErrorCode.FindStringSubmatch(raw);len(m)>1{return errors.New("AppleScript вернул код "+m[1]+". Действие не подтверждено")}
 return errors.New("AppleScript не подтвердил действие. Проверь приложение и разрешения")
}
func permissionStatus(ctx context.Context,interactive bool)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 if !interactive{return ok(object{"message":"Проверка разрешений доступна кнопкой «Проверить разрешения»; macOS подтверждает доступ вручную"})}
 probes:=[]struct{name,script string}{
  {"Универсальный доступ / System Events",`tell application "System Events" to count windows of application process "Finder"`},
  {"Автоматизация Chrome",`tell application "Google Chrome" to count windows`},
  {"JavaScript в Chrome",`tell application "Google Chrome"
 if (count of windows) is 0 then error "Нет окна Chrome"
 return execute active tab of front window javascript "'homeflow-ok'"
 end tell`},
  {"Автоматизация Заметок",`tell application "Notes" to count accounts`},
 }
 lines:=[]string{}
 for _,p:=range probes{
  if ctx.Err()!=nil{lines=append(lines,p.name+": проверка прервана");continue}
  _,e:=macScript(ctx,p.script)
  if e==nil{lines=append(lines,p.name+": доступ получен")}else if p.name=="JavaScript в Chrome"{lines=append(lines,p.name+": не подтверждён. Chrome → Вид → Разработчик → Разрешить JavaScript из событий Apple")}else{lines=append(lines,p.name+": "+e.Error())}
 }
 return ok(object{"message":strings.Join(lines,"\n")})
}
func openPermissionSettings(ctx context.Context)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 if e:=exec.CommandContext(ctx,"/usr/bin/open","x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility").Run();e!=nil{return failure(errors.New("Не удалось открыть настройки"))}
 return ok(object{"message":"Открыт раздел Универсальный доступ. Включи Home Flow; если его нет, добавь приложение кнопкой +. Сброс не требуется."})
}
