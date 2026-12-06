package main
import (
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "strings"
 "testing"
)
func TestV17ArchiveSelection(t *testing.T){
 root:=t.TempDir()
 for _,n:=range []string{"Home-Flow-16.zip","Home-Flow-17.zip","Other.zip"}{if e:=os.WriteFile(filepath.Join(root,n),[]byte("test"),0600);e!=nil{t.Fatal(e)}}
 if e:=os.Symlink(filepath.Join(root,"Other.zip"),filepath.Join(root,"Link.zip"));e!=nil{t.Fatal(e)}
 if p,e:=findArchive(root,"Home-Flow-17");e!=nil||filepath.Base(p)!="Home-Flow-17.zip"{t.Fatal(p,e)}
 for _,q:=range []string{"Home Flow","../Other.zip","Link","!!!",""}{if _,e:=findArchive(root,q);e==nil{t.Fatal("accepted",q)}}
}
func TestV17CommandPreviewSafety(t *testing.T){
 for _,s:=range []string{"echo ok","cd ~/Downloads && ls","ls -la"}{if !safePasteText(s){t.Fatal(s)}}
 for _,s:=range []string{"","echo ok\n","echo ok\r","echo \x1b","a\u2028b","a\u202eb",strings.Repeat("x",8193)}{if safePasteText(s){t.Fatal("unsafe accepted")}}
 if strings.Contains(terminalPasteScript,"keystroke")||strings.Contains(terminalPasteScript,"key code"){t.Fatal("must not execute or inject text")}
}
func TestV17ArtistAlias(t *testing.T){
 if musicWords("Славецкий")!=musicWords("Словецкий")||musicWords("Slovetsky")!=musicWords("Словецкий"){t.Fatal("artist alias")}
}
func TestV17WebRead(t *testing.T){
 if _,e:=exec.LookPath("node");e!=nil{t.Skip("Node required")}
 runner:=`
 const vm=require('node:vm'),assert=require('node:assert/strict');
 let clicks=0;
 const button={getAttribute:k=>k==='aria-label'?'Read aloud':'',disabled:false,getClientRects:()=>[1],click:()=>clicks++};
 const msg={closest:()=>({querySelectorAll:()=>[button]})};
 const document={querySelectorAll:()=>[msg,msg]};
 const location={origin:'https://chatgpt.com'};
 const run=()=>vm.runInNewContext(process.argv[1],{document,location});
 assert.equal(run(),'press_accepted');assert.equal(clicks,1);
 button.disabled=true;assert.equal(run(),'missing_button');assert.equal(clicks,1);
 location.origin='https://example.com';assert.equal(run(),'not_chatgpt');assert.equal(clicks,1);
 `
 b,e:=exec.Command("node","-e",runner,chatGPTWebReadJS).CombinedOutput();if e!=nil{t.Fatalf("%v: %s",e,b)}
}
func TestV17NativeScripts(t *testing.T){
 if runtime.GOOS!="darwin"{t.Skip("requires macOS")}
 for name,s:=range map[string]string{"terminal":terminalPasteScript,"chatgpt":chatGPTWebScript}{
  t.Run(name,func(t *testing.T){b,e:=exec.Command("/usr/bin/osacompile","-o",filepath.Join(t.TempDir(),"test.scpt"),"-e",s).CombinedOutput();if e!=nil{t.Fatalf("%v: %s",e,b)}})
 }
}
