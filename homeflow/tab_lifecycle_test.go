package main
import("testing";"time")
func TestTabLifecycle(t *testing.T){
 start:=time.Now();var s tabLifecycle
 if s.due(start.Add(time.Hour)){t.Fatal("unopened app must not quit")}
 s.update("unknown",false,start)
 if s.due(start.Add(time.Hour)){t.Fatal("unknown close armed quit")}
 s.update("a",true,start);s.update("b",true,start)
 s.update("a",false,start.Add(time.Second))
 if s.due(start.Add(time.Hour)){t.Fatal("remaining tab must keep app alive")}
 s.update("b",false,start.Add(2*time.Second))
 if s.due(start.Add(3*time.Second)){t.Fatal("grace missing")}
 s.update("c",true,start.Add(4*time.Second))
 if s.due(start.Add(time.Hour)){t.Fatal("reload/other tab must cancel quit")}
 s.update("c",false,start.Add(5*time.Second))
 s.update("c",false,start.Add(6*time.Second))
 if !s.due(start.Add(13*time.Second)){t.Fatal("last tab did not schedule quit")}
 if s.due(start.Add(14*time.Second))||s.update("d",true,start.Add(14*time.Second)){t.Fatal("shutdown must be one shot")}
}
func TestTabIDs(t *testing.T){
 if !validTabID("0123456789abcdef0123456789abcdef")||validTabID("bad"){t.Fatal("invalid id handling")}
}
