package main
import (
 "context"
 "crypto/rand"
 "encoding/hex"
 "errors"
 "os"
 "os/exec"
 "path/filepath"
 "strings"
 "sync"
 "time"
)
type downloadMove struct {
 Name string `json:"name"`
 Folder string `json:"folder"`
 info os.FileInfo
}
type downloadsManager struct{
 root string
 organization string
 mu sync.Mutex
 id string
 expires time.Time
 moves []downloadMove
}
func newDownloadsManager()*downloadsManager{
 home,_:=os.UserHomeDir()
 return &downloadsManager{root:filepath.Join(home,"Downloads"),organization:"Разобранное"}
}
func downloadFolder(name string)string{
 if strings.HasPrefix(name,"."){return ""}
 switch strings.ToLower(filepath.Ext(name)){
 case ".jpg",".jpeg",".png",".webp",".gif",".heic",".tiff",".svg",".avif":return "Изображения"
 case ".pdf",".doc",".docx",".txt",".rtf",".xls",".xlsx",".csv",".ppt",".pptx",".pages",".numbers",".key":return "Документы"
 case ".mov",".mp4",".mkv",".webm",".avi":return "Видео"
 case ".mp3",".wav",".flac",".m4a",".ogg",".aac":return "Аудио"
 case ".zip",".7z",".rar",".tar",".gz":return "Архивы"
 case ".dmg",".pkg":return "Установщики"
 case ".psd",".ai",".fig",".sketch",".indd",".afdesign":return "Дизайн"
 default:return ""
 }
}
func (d *downloadsManager) checkRoot()error{
 if !filepath.IsAbs(d.root){return errors.New("Папка Загрузки недоступна")}
 s,e:=os.Lstat(d.root)
 if e!=nil||!s.IsDir()||s.Mode()&os.ModeSymlink!=0{return errors.New("Папка Загрузки недоступна или является ссылкой")}
 return nil
}
func (d *downloadsManager) open(ctx context.Context)object{
 if e:=d.checkRoot();e!=nil{return failure(e)}
 if e:=exec.CommandContext(ctx,"/usr/bin/open",d.root).Run();e!=nil{return failure(errors.New("Finder не открыл Загрузки"))}
 return ok(object{"status":"opened"})
}
func (d *downloadsManager) destination(folder string)(string,error){
 dir:=d.root
 if d.organization!=""{
  if d.organization!="Разобранное"{return "",errors.New("Недопустимая папка")}
  dir=filepath.Join(dir,d.organization)
  if st,e:=os.Lstat(dir);e==nil{if !st.IsDir()||st.Mode()&os.ModeSymlink!=0{return "",errors.New("Папка сортировки недоступна")}}else if !os.IsNotExist(e){return "",e}
 }
 return filepath.Join(dir,folder),nil
}
func (d *downloadsManager) preview(local bool)object{
 d.mu.Lock();defer d.mu.Unlock()
 if e:=d.checkRoot();e!=nil{return failure(e)}
 entries,e:=os.ReadDir(d.root);if e!=nil{return failure(errors.New("Нет доступа к Загрузкам. Разреши доступ при запросе macOS"))}
 moves:=[]downloadMove{}
 counts:=map[string]int{}
 now:=time.Now()
 for _,v:=range entries{
  if len(moves)>=100{break}
  folder:=downloadFolder(v.Name());if folder==""{continue}
  info,e:=v.Info();if e!=nil||!info.Mode().IsRegular()||now.Sub(info.ModTime())<10*time.Minute{continue}
  destDir,e:=d.destination(folder);if e!=nil{continue}
  if st,e:=os.Lstat(destDir);e==nil{if !st.IsDir()||st.Mode()&os.ModeSymlink!=0{continue}}else if !os.IsNotExist(e){continue}
  if _,e:=os.Lstat(filepath.Join(destDir,v.Name()));!os.IsNotExist(e){continue}
  moves=append(moves,downloadMove{Name:v.Name(),Folder:folder,info:info});counts[folder]++
 }
 if !local{return ok(object{"count":len(moves),"categories":counts,"note":"План отображается локально; перемещение только после нажатия кнопки, без удаления"})}
 raw:=make([]byte,16);if _,e=rand.Read(raw);e!=nil{return failure(errors.New("Не удалось создать план"))}
 d.id=hex.EncodeToString(raw);d.expires=now.Add(5*time.Minute);d.moves=moves
 return ok(object{"id":d.id,"moves":moves,"count":len(moves),"organization":d.organization})
}
func (d *downloadsManager) apply(id string)object{
 d.mu.Lock();defer d.mu.Unlock()
 if id==""||id!=d.id||time.Now().After(d.expires){return failure(errors.New("План устарел. Создай новый"))}
 moves:=d.moves;d.id="";d.moves=nil
 if e:=d.checkRoot();e!=nil{return failure(e)}
 moved,skipped:=0,0
 for _,m:=range moves{
  src:=filepath.Join(d.root,m.Name);dir,e:=d.destination(m.Folder);if e!=nil{skipped++;continue};dst:=filepath.Join(dir,m.Name)
  info,e:=os.Lstat(src)
  if e!=nil||!info.Mode().IsRegular()||!os.SameFile(info,m.info)||info.Size()!=m.info.Size()||!info.ModTime().Equal(m.info.ModTime()){skipped++;continue}
  if d.organization!=""{parent:=filepath.Join(d.root,d.organization);if e=os.Mkdir(parent,0755);e!=nil&&!os.IsExist(e){skipped++;continue};st,e:=os.Lstat(parent);if e!=nil||!st.IsDir()||st.Mode()&os.ModeSymlink!=0{skipped++;continue}}
  if e=os.Mkdir(dir,0755);e!=nil&&!os.IsExist(e){skipped++;continue}
  st,e:=os.Lstat(dir);if e!=nil||!st.IsDir()||st.Mode()&os.ModeSymlink!=0{skipped++;continue}
  // Hard link refuses an existing destination; source is removed only after the new
  // link is verified. If interrupted, the worst case is a duplicate, not data loss.
  if e=os.Link(src,dst);e!=nil{skipped++;continue}
  a,e1:=os.Lstat(src);b,e2:=os.Lstat(dst)
  if e1!=nil||e2!=nil||!os.SameFile(a,info)||!os.SameFile(b,info)||a.Size()!=info.Size()||!a.ModTime().Equal(info.ModTime()){skipped++;continue}
  if e=os.Remove(src);e!=nil{skipped++;continue}
  moved++
 }
 return ok(object{"moved":moved,"skipped":skipped})
}
