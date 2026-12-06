package main
import (
 "context"
 "strings"
 "testing"
)
func TestV19PermissionDiagnostics(t *testing.T){
 for _,c:=range []struct{raw,want string}{
  {"execution error: Not authorized to send Apple events (-1743)","Автоматизацию"},
  {"execution error: not allowed to send keystrokes (1002)","Универсальный доступ"},
  {"execution error: can't get button (-1728)","не обязательно"},
  {"syntax error (-2741)","ошибка реализации"},
  {"unrecognized failure","Причина не установлена"},
 }{if e:=macDiagnostic(nil,c.raw);!strings.Contains(e.Error(),c.want){t.Fatal(c,e)}}
 if !strings.Contains(macDiagnostic(context.DeadlineExceeded,"").Error(),"причина не установлена"){t.Fatal("timeout misclassified")}
}
func TestV19PermissionReport(t *testing.T){
 items:=[]permissionItem{{"accessibility","AX","granted",""},{"chrome","Chrome","unknown","timeout"},{"chrome_js","JS","blocked","disabled"},{"screen","Screen","denied",""}}
 r:=permissionResult(items);if r["next"]!="chrome_js"{t.Fatal(r)}
 if !strings.Contains(r["message"].(string),"не подтверждено"){t.Fatal(r)}
 if r:=permissionResult([]permissionItem{{"a","AX","granted",""},{"b","Chrome","unchecked",""}});r["next"]!=""{t.Fatal(r)}
}
