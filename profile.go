package main
import("encoding/json";"net/http";"os";"path/filepath";"strings")
type LocalProfile struct{Username string `json:"username"`}
func readProfile(dir string)(LocalProfile,error){var v LocalProfile;f,e:=os.Open(filepath.Join(dir,"profile.json"));if os.IsNotExist(e){return v,nil};if e!=nil{return v,e};defer f.Close();e=decodeBoundedJSON(f,4096,&v);return v,e}
func(a *App)handleProfile(w http.ResponseWriter,r *http.Request){
 a.mu.Lock();defer a.mu.Unlock()
 if r.Method=="GET"{v,e:=readProfile(a.dir);if e!=nil{output(w,500,map[string]string{"error":"Ошибка чтения профиля"});return};output(w,200,v);return}
 if r.Method!="POST"{output(w,405,map[string]string{"error":"Method not allowed"});return}
 var v LocalProfile;if e:=decodeBoundedJSON(http.MaxBytesReader(w,r.Body,4096),4096,&v);e!=nil{output(w,400,map[string]string{"error":"Некорректный запрос"});return}
 n:=strings.TrimPrefix(strings.TrimSpace(v.Username),"@");if !username.MatchString(n){output(w,400,map[string]string{"error":"Введите корректный username"});return};v.Username="@"+n
 f,e:=os.CreateTemp(a.dir,".profile-");if e!=nil{output(w,500,map[string]string{"error":"Ошибка сохранения профиля"});return};defer os.Remove(f.Name())
 e=json.NewEncoder(f).Encode(v);if e==nil{e=f.Sync()};closeErr:=f.Close();if e==nil{e=closeErr};if e==nil{e=os.Rename(f.Name(),filepath.Join(a.dir,"profile.json"))};if e!=nil{output(w,500,map[string]string{"error":"Ошибка сохранения профиля"});return};output(w,200,v)
}
