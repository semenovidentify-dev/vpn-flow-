package main
import (
 "strings"
 "testing"
)
func TestV21DiagnosticVersion(t *testing.T){
 if diagnosticIdentity()["version"]!="21"{t.Fatal("version mismatch")}
}
func TestV21DiagnosticPreclick(t *testing.T){
 d:=&diagnosticSession{}
 id:=d.begin()
 if !d.mark(id,"ready"){t.Fatal("ready")}
 if _,p:=d.status(id);p{t.Fatal("unexpected press")}
 if !d.mark(id,"press"){t.Fatal("press")}
 if _,p:=d.status(id);!p{t.Fatal("preclick not detected")}
}
func TestV21ErrorClassification(t *testing.T){
 if s:=macDiagnostic(nil,"execution error: can't get button (-1728)").Error();!strings.Contains(s,"не обязательно"){t.Fatal(s)}
}
