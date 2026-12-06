package main
import (
 "context"
 "image"
 "image/color"
 "image/png"
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "strings"
 "testing"
 "time"
)
func TestScreenshotPNGValidation(t *testing.T){
 path:=filepath.Join(t.TempDir(),"test.png")
 if e:=os.WriteFile(path,[]byte("not png"),0600);e!=nil{t.Fatal(e)}
 if validScreenshotPNG(path){t.Fatal("accepted non-PNG")}
 f,e:=os.Create(path);if e!=nil{t.Fatal(e)}
 img:=image.NewRGBA(image.Rect(0,0,8,8));img.Set(3,3,color.RGBA{R:255,A:255})
 e=png.Encode(f,img);f.Close();if e!=nil||!validScreenshotPNG(path){t.Fatal("PNG rejected",e)}
 if runtime.GOOS!="darwin"||os.Getenv("GITHUB_ACTIONS")!="true"{return}
 // Hosted CI only; never overwrite a developer's personal clipboard in unit tests.
 ctx,cancel:=context.WithTimeout(context.Background(),8*time.Second);defer cancel()
 if e:=copyScreenshotPNG(ctx,path);e!=nil{t.Fatal(e)}
 // Verify exact bytes using a fixed script on the isolated CI desktop.
 script:=`ObjC.import('AppKit');function run(argv){var expected=$.NSData.dataWithContentsOfFile(argv[0]);var actual=$.NSPasteboard.generalPasteboard.dataForType($.NSPasteboardTypePNG);return actual&&actual.isEqualToData(expected)?'same':'different';}`
 out,e:=exec.CommandContext(ctx,"/usr/bin/osascript","-l","JavaScript","-e",script,path).Output()
 if e!=nil||strings.TrimSpace(string(out))!="same"{t.Fatal("clipboard did not contain exact PNG",e)}
}
