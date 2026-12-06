package main
import (
 "bytes"
 "crypto/sha256"
 "encoding/hex"
 "io"
 "log"
 "os"
 "path/filepath"
 "strings"
)
const voiceHostProtocol="22.3"
const uiMaxBytes=2*1024*1024
func privateUIFile(path string,limit int64)([]byte,error){
 info,e:=os.Lstat(path)
 if e!=nil{return nil,e}
 if !info.Mode().IsRegular()||info.Mode().Perm()&0077!=0||info.Size()>limit{return nil,os.ErrPermission}
 f,e:=os.Open(path);if e!=nil{return nil,e};defer f.Close()
 opened,e:=f.Stat();if e!=nil||!os.SameFile(info,opened){return nil,os.ErrPermission}
 data,e:=io.ReadAll(io.LimitReader(f,limit+1));if e!=nil{return nil,e};if int64(len(data))>limit{return nil,os.ErrInvalid}
 return data,nil
}
func validVoiceUI(page []byte)bool{
 return len(page)>4096&&len(page)<=uiMaxBytes&&bytes.Contains(page,[]byte("<meta name=\"homeflow-host\" content=\""+voiceHostProtocol+"\">"))&&bytes.Count(page,[]byte("\"__LOCAL_KEY__\""))==1&&bytes.Count(page,[]byte("\"__LOCAL_TOKEN__\""))==1
}
func loadVoiceUI(path string,fallback []byte)[]byte{
 dir,e:=os.Lstat(filepath.Dir(path));if e!=nil||!dir.IsDir()||dir.Mode().Perm()&0077!=0{return fallback}
 page,e:=privateUIFile(path,uiMaxBytes);if e!=nil{return fallback}
 pin,e:=privateUIFile(path+".sha256",128);if e!=nil{return fallback}
 sum:=sha256.Sum256(page)
 if strings.TrimSpace(string(pin))!=hex.EncodeToString(sum[:])||!validVoiceUI(page){log.Print("Home Flow: UI update rejected, using bundled interface");return fallback}
 return page
}
