package main
import(
 "crypto/sha256"
 "encoding/hex"
 "os"
 "path/filepath"
 "testing"
)
func TestV22VoiceUI(t *testing.T){
 bundled,e:=assets.ReadFile("index.html");if e!=nil||!validVoiceUI(bundled){t.Fatal("bundled UI is incompatible",e)}
 root:=t.TempDir();_ = os.Chmod(root,0700)
 path:=filepath.Join(root,"index.html")
 updated:=append(append([]byte{},bundled...),[]byte("\n<!-- UI update test -->")...)
 if e=os.WriteFile(path,updated,0600);e!=nil{t.Fatal(e)}
 sum:=sha256.Sum256(updated)
 if e=os.WriteFile(path+".sha256",[]byte(hex.EncodeToString(sum[:])),0600);e!=nil{t.Fatal(e)}
 if string(loadVoiceUI(path,bundled))!=string(updated){t.Fatal("valid update ignored")}
 _=os.Chmod(path,0644)
 if string(loadVoiceUI(path,bundled))!=string(bundled){t.Fatal("nonprivate update accepted")}
 _=os.Chmod(path,0600)
 _=os.WriteFile(path+".sha256",[]byte("wrong"),0600)
 if string(loadVoiceUI(path,bundled))!=string(bundled){t.Fatal("corrupt update accepted")}
 if validVoiceUI([]byte("arbitrary HTML")){t.Fatal("invalid UI accepted")}
}
