package main
import (
 "encoding/json"
 "errors"
 "os"
 "path/filepath"
 "strings"
 "sync"
 "time"
)
type habitCount struct{
 Count int `json:"count"`
 Morning int `json:"morning"`
 Day int `json:"day"`
 Evening int `json:"evening"`
 Night int `json:"night"`
}
type habitData struct{
 Enabled bool `json:"enabled"`
 Counts map[string]habitCount `json:"counts"`
}
type habitsStore struct{path string;mu sync.Mutex}
func (s *habitsStore) load()(habitData,error){
 b,e:=os.ReadFile(s.path)
 if os.IsNotExist(e){return habitData{Enabled:true,Counts:map[string]habitCount{}},nil}
 var v habitData
 if e!=nil{return v,e}
 if len(b)>65536||json.Unmarshal(b,&v)!=nil{return v,errors.New("Локальная статистика повреждена")}
 if v.Counts==nil{v.Counts=map[string]habitCount{}}
 return v,nil
}
func (s *habitsStore) save(v habitData)error{
 b,e:=json.Marshal(v);if e!=nil{return e}
 return atomicPrivateFile(s.path,b)
}
func habitKey(name string,a map[string]string,r object)string{
 if r["ok"]!=true{return ""}
 switch name{
 case "browser":
  if a["action"]=="site"&&browserSites[a["value"]]!=""{return "site:"+a["value"]}
 case "open_app":
  if len(macApps[a["app"]])>0{return "app:"+a["app"]}
 case "music":
  if a["action"]=="play"&&(r["status"]=="acknowledged"||r["status"]=="already_set"){return "music:play"}
  if a["action"]=="pause"&&(r["status"]=="acknowledged"||r["status"]=="already_set"){return "music:pause"}
 case "display":
  if a["action"]=="on"||a["action"]=="off"{return "display:"+a["action"]}
 }
 return ""
}
func (s *habitsStore) record(name string,a map[string]string,r object,now time.Time){
 k:=habitKey(name,a,r);if k==""{return}
 s.mu.Lock();defer s.mu.Unlock()
 v,e:=s.load();if e!=nil||!v.Enabled{return}
 c:=v.Counts[k];if c.Count>=100000{return};c.Count++
 switch h:=now.Hour();{case h>=6&&h<12:c.Morning++;case h>=12&&h<18:c.Day++;case h>=18&&h<24:c.Evening++;default:c.Night++}
 v.Counts[k]=c;_ = s.save(v)
}
func (s *habitsStore) command(action string)object{
 s.mu.Lock();defer s.mu.Unlock()
 v,e:=s.load()
 if action=="clear"{v=habitData{Enabled:false,Counts:map[string]habitCount{}};e=s.save(v)}else if e==nil{
  switch action{
  case "enable":v.Enabled=true;e=s.save(v)
  case "disable":v.Enabled=false;e=s.save(v)
  case "status":
  default:return failure(errors.New("Неизвестная настройка"))
  }
 }
 if e!=nil{return failure(errors.New("Не удалось прочитать или сохранить локальные привычки"))}
 return ok(object{"enabled":v.Enabled,"count":len(v.Counts)})
}
func (s *habitsStore) summary()object{
 s.mu.Lock();defer s.mu.Unlock()
 v,e:=s.load();if e!=nil{return failure(errors.New("Локальная статистика недоступна"))}
 if !v.Enabled{return ok(object{"enabled":false,"habits":map[string]habitCount{}})}
 out:=map[string]habitCount{}
 for k,c:=range v.Counts{if c.Count>=2{out[k]=c}}
 return ok(object{"enabled":true,"habits":out,"note":"Только агрегаты успешных явных команд Home Flow, не история активности Mac. Предлагай, но не запускай действие сам."})
}
func atomicPrivateFile(path string,b []byte)error{
 if e:=os.MkdirAll(filepath.Dir(path),0700);e!=nil{return e}
 f,e:=os.CreateTemp(filepath.Dir(path),".homeflow-private-*");if e!=nil{return e}
 defer os.Remove(f.Name())
 if e=f.Chmod(0600);e!=nil{f.Close();return e}
 if _,e=f.Write(b);e!=nil{f.Close();return e}
 if e=f.Close();e!=nil{return e}
 return os.Rename(f.Name(),path)
}
func validGeminiKey(key string)bool{
 if len(key)<20||len(key)>512{return false}
 for _,r:=range key{if !((r>='a'&&r<='z')||(r>='A'&&r<='Z')||(r>='0'&&r<='9')||r=='_'||r=='-'||r=='.'){return false}}
 return true
}
func readGeminiKey(path string)string{
 b,e:=os.ReadFile(path);if e!=nil||len(b)>1024{return ""}
 k:=strings.TrimSpace(string(b));if !validGeminiKey(k){return ""};return k
}
func loadGeminiKey(path,bundle,env string)string{
 if validGeminiKey(strings.TrimSpace(env)){return strings.TrimSpace(env)}
 if k:=readGeminiKey(path);k!=""{return k}
 if k:=readGeminiKey(bundle);k!=""{_ = atomicPrivateFile(path,[]byte(k));return k}
 return ""
}
