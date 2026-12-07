package main

import (
 "context"
 "sync"
 "testing"
)

func TestModule06RegistryStableConcurrent(t *testing.T){
 s:=&workstationStore{}
 var wg sync.WaitGroup
 out:=make(chan *moduleRegistry,32)
 for i:=0;i<32;i++{wg.Add(1);go func(){defer wg.Done();out<-workstationModules(s)}()}
 wg.Wait();close(out)
 first:=workstationModules(s)
 for r:=range out{if r!=first{t.Fatal("registry rebuilt")}}
 if len(first.capabilities())!=13{t.Fatal(first.capabilities())}
 if workstationModules(&workstationStore{})==first{t.Fatal("cross-store registry")}
}
func TestModule06RegistryBindsActionAndCopiesSchema(t *testing.T){
 calls:=0;args:=[]string{"action","query"}
 r:=newModuleRegistry(moduleSkill{name:"fixture",permission:"none",args:args,run:func(context.Context,map[string]string)object{calls++;return ok(object{})}})
 args[1]="shell"
 for _,a:=range []map[string]string{{"action":"other"},{"action":"fixture","shell":"bad"}}{v,found:=r.invoke(context.Background(),"fixture",a);if !found||v["ok"]!=false{t.Fatal(v,found)}}
 if calls!=0{t.Fatal("invalid action executed")}
 v,_:=r.invoke(context.Background(),"fixture",map[string]string{"action":"fixture","query":"safe"});if v["ok"]!=true||calls!=1{t.Fatal(v,calls)}
}
