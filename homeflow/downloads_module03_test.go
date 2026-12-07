//go:build (darwin || linux) && cgo

package main

import (
 "encoding/json"
 "os"
 "path/filepath"
 "strings"
 "testing"
 "time"
)
func module03Plan(t *testing.T,root,name string)*downloadsManager{
 t.Helper()
 src:=filepath.Join(root,name)
 if e:=os.WriteFile(src,[]byte("original"),0600);e!=nil{t.Fatal(e)}
 old:=time.Now().Add(-time.Hour)
 if e:=os.Chtimes(src,old,old);e!=nil{t.Fatal(e)}
 d:=&downloadsManager{root:root,organization:"Разобранное"}
 r:=d.preview(true);if r["ok"]!=true||r["count"]!=1{t.Fatal(r)}
 return d
}
func TestModule03MoveOriginalAndReport(t *testing.T){
 root:=t.TempDir();d:=module03Plan(t,root,"private.pdf")
 before,e:=os.Stat(filepath.Join(root,"private.pdf"));if e!=nil{t.Fatal(e)}
 r:=d.apply(d.id)
 if r["moved"]!=1||r["skipped"]!=0||r["unconfirmed"]!=0{t.Fatal(r)}
 after,e:=os.Stat(filepath.Join(root,"Разобранное","Документы","private.pdf"))
 if e!=nil||!os.SameFile(before,after){t.Fatal("not same original",e)}
 if _,e=os.Lstat(filepath.Join(root,"private.pdf"));!os.IsNotExist(e){t.Fatal("original remains",e)}
 b,_:=json.Marshal(d.lastReport())
 if strings.Contains(string(b),"private.pdf")||strings.Contains(string(b),root)||!strings.Contains(string(b),"documents"){t.Fatal(string(b))}
}
func TestModule03CollisionAndSymlink(t *testing.T){
 for _,symlink:=range []bool{false,true}{
  root:=t.TempDir();d:=module03Plan(t,root,"a.pdf")
  parent:=filepath.Join(root,"Разобранное")
  if e:=os.Mkdir(parent,0755);e!=nil{t.Fatal(e)}
  target:=filepath.Join(parent,"Документы")
  if symlink{if e:=os.Symlink(t.TempDir(),target);e!=nil{t.Fatal(e)}}else{
   if e:=os.Mkdir(target,0755);e!=nil{t.Fatal(e)}
   if e:=os.WriteFile(filepath.Join(target,"a.pdf"),[]byte("existing"),0600);e!=nil{t.Fatal(e)}
  }
  r:=d.apply(d.id);if r["moved"]!=0||r["skipped"]!=1{t.Fatal(r)}
  b,e:=os.ReadFile(filepath.Join(root,"a.pdf"));if e!=nil||string(b)!="original"{t.Fatal(e,string(b))}
  if !symlink{b,e=os.ReadFile(filepath.Join(target,"a.pdf"));if e!=nil||string(b)!="existing"{t.Fatal("overwritten",e)}}
 }
}
func TestModule03PrivateProjectNameNotInReport(t *testing.T){
 r:=makeDownloadReport([]downloadItemResult{{Name:"private-name.pdf",Destination:"private-project",Status:"unconfirmed",Category:downloadPublicCategory(downloadMove{Folder:"private-project",Project:true})}})
 d:=&downloadsManager{actual:&r}
 b,_:=json.Marshal(d.lastReport());if strings.Contains(string(b),"private")||r.Unconfirmed!=1||r.Moved!=0{t.Fatal(string(b))}
}
