package main

import (
 "context"
 "errors"
 "os"
 "path/filepath"
 "testing"
)
func TestModule03DiscoverApps(t *testing.T){
 root:=t.TempDir()
 for _,n:=range []string{"Freeform.app","My Utility.app","Google Chrome.app"}{
  if e:=os.Mkdir(filepath.Join(root,n),0700);e!=nil{t.Fatal(e)}
 }
 read:=func(_ context.Context,p string)(installedMacApp,error){return installedMacApp{Name:filepath.Base(p),ID:"test.bundle.id",Path:p},nil}
 for _,q:=range []string{"Freeform","фриформ","My Utility","chrome"}{
  if _,e:=discoverMacApp(context.Background(),q,[]string{root},read);e!=nil{t.Fatal(q,e)}
 }
 for _,q:=range []string{"/bin/sh","; touch test","../Freeform","not installed"}{
  if _,e:=discoverMacApp(context.Background(),q,[]string{root},read);e==nil{t.Fatal(q)}
 }
 sub:=filepath.Join(root,"another");if e:=os.MkdirAll(filepath.Join(sub,"Freeform.app"),0700);e!=nil{t.Fatal(e)}
 if _,e:=discoverMacApp(context.Background(),"Freeform",[]string{root},read);!errors.Is(e,errAppAmbiguous){t.Fatal(e)}
}
func TestModule03DiscoverDoesNotFollowSymlinks(t *testing.T){
 root:=t.TempDir()
 target:=filepath.Join(t.TempDir(),"Secret.app");if e:=os.Mkdir(target,0700);e!=nil{t.Fatal(e)}
 if e:=os.Symlink(target,filepath.Join(root,"Secret.app"));e!=nil{t.Fatal(e)}
 read:=func(_ context.Context,p string)(installedMacApp,error){t.Fatal("symlink was read",p);return installedMacApp{},nil}
 if _,e:=discoverMacApp(context.Background(),"Secret",[]string{root},read);e==nil{t.Fatal("symlink resolved")}
}
