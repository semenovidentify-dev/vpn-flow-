package main

import (
 "context"
 "encoding/json"
 "os"
 "path/filepath"
 "strings"
 "testing"
)
func scanFixture04(t *testing.T)string{
 t.Helper();root:=t.TempDir()
 for name,body:=range map[string]string{"tea.pdf":"same data","tea copy.pdf":"same data","other.pdf":"DIFF DATA","secret.txt":"same data",".hidden.pdf":"same data"}{
  if e:=os.WriteFile(filepath.Join(root,name),[]byte(body),0600);e!=nil{t.Fatal(e)}
 }
 if e:=os.Link(filepath.Join(root,"tea.pdf"),filepath.Join(root,"tea alias.pdf"));e!=nil{t.Fatal(e)}
 if e:=os.Symlink(filepath.Join(root,"tea.pdf"),filepath.Join(root,"tea symlink.pdf"));e!=nil{t.Fatal(e)}
 return root
}
func TestModule04NameSearchPrivacy(t *testing.T){
 root:=scanFixture04(t)
 r:=scanFiles(context.Background(),[]fileScanRoot{{"downloads",root}},"search",fileScanQuery("tea"))
 if len(r.Items)!=3||r.Partial{t.Fatal(r)}
 b,e:=json.Marshal(r);if e!=nil||strings.Contains(string(b),root)||strings.Contains(string(b),"secret"){t.Fatal(string(b),e)}
 for _,q:=range []string{"","/etc/passwd","../tea","a","tea\n","\ttea","tea\u202e","tea\u2028"}{if fileScanQuery(q)!=""{t.Fatal(q)}}
}
func TestModule04DuplicatesDistinguishHardlinks(t *testing.T){
 root:=scanFixture04(t)
 r:=scanFiles(context.Background(),[]fileScanRoot{{"downloads",root}},"duplicates","")
 if r.Groups!=1||r.DistinctExtra!=1||len(r.Items)!=3||r.Partial{t.Fatal(r)}
 hard:=0;for _,v:=range r.Items{if v.HardLink{hard++}}
 if hard!=1{t.Fatal(hard)}
 if _,e:=os.Stat(filepath.Join(root,"tea copy.pdf"));e!=nil{t.Fatal("scan modified file",e)}
}
func TestModule04ChangedPathRejected(t *testing.T){
 root:=scanFixture04(t)
 r:=scanFiles(context.Background(),[]fileScanRoot{{"downloads",root}},"search","tea.pdf")
 if len(r.Items)!=1{t.Fatal(r)}
 v:=r.Items[0];if e:=os.Rename(v.path,v.path+".old");e!=nil{t.Fatal(e)}
 if e:=os.WriteFile(v.path,[]byte("same data"),0600);e!=nil{t.Fatal(e)}
 if scanValidItem(v){t.Fatal("replacement accepted")}
}
func TestModule04CancelledAndInvalidScope(t *testing.T){
 root:=scanFixture04(t);ctx,cancel:=context.WithCancel(context.Background());cancel()
 r:=scanFiles(ctx,[]fileScanRoot{{"downloads",root}},"duplicates","")
 if !r.Partial||len(r.Items)!=0{t.Fatal(r)}
 if _,e:=fileScanRoots(root,"../../");e==nil{t.Fatal("arbitrary scope")}
}
