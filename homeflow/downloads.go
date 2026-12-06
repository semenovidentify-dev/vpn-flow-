package main
import (
 "context"
 "crypto/rand"
 "encoding/hex"
 "errors"
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "strconv"
 "strings"
 "sync"
 "time"
)
type downloadMove struct {
 Name string `json:"name"`
 Folder string `json:"folder"`
 Destination string `json:"destination,omitempty"`
 Project bool `json:"project,omitempty"`
 info os.FileInfo
}
type downloadsManager struct{
 root string
 organization string
 mu sync.Mutex
 id string
 expires time.Time
 moves []downloadMove
 period string
 date string
 truncated bool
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
func (d *downloadsManager) preview(local bool)object{return d.previewFor(local,"")}
func (d *downloadsManager) previewFor(local bool,query string)object{r:=d.previewPeriod(local,query,"all","");if !local{delete(r,"id")};return r}
func (d *downloadsManager) previewPeriod(local bool,query,period,date string)object{
 d.mu.Lock();defer d.mu.Unlock()
 if e:=d.checkRoot();e!=nil{return failure(e)}
 entries,e:=os.ReadDir(d.root);if e!=nil{return failure(errors.New("Нет доступа к Загрузкам. Разреши доступ при запросе macOS"))}
 project,e:=requestedProject(query);if e!=nil{return failure(e)}
 now:=time.Now()
 start,end,e:=downloadDateRange(now,period,date);if e!=nil{return failure(e)}
 inferred:=inferProjectNames(entries)
 moves:=[]downloadMove{}
 counts:=map[string]int{}
 truncated:=false
 for _,v:=range entries{
  info,e:=v.Info();if e!=nil||now.Sub(info.ModTime())<10*time.Minute{continue}
  when:=downloadFileDate(info)
  if !start.IsZero()&&(when.Before(start)||!when.Before(end)){continue}
  folder:=downloadFolder(v.Name());isProject:=false
  if d.organization!=""||project!=""{
   if project!=""{if !matchesProject(v.Name(),project){continue};folder=project;isProject=true
   }else if p:=knownProject(v.Name());p!=""{folder=p;isProject=true
   }else if p:=inferred[v.Name()];p!=""{folder=p;isProject=true}
  }
  if folder==""||unsafeDownloadName(v.Name()){continue}
  if !info.Mode().IsRegular()&&!(isProject&&folder=="Home Flow"&&info.IsDir()&&canArchiveHomeFlow(filepath.Join(d.root,v.Name()))){continue}
  destDir,e:=d.moveDestination(folder,isProject);if e!=nil{continue}
  if st,e:=os.Lstat(destDir);e==nil{if !st.IsDir()||st.Mode()&os.ModeSymlink!=0{continue}}else if !os.IsNotExist(e){continue}
  if _,e:=os.Lstat(filepath.Join(destDir,v.Name()));!os.IsNotExist(e){continue}
  rel,e:=filepath.Rel(d.root,destDir);if e!=nil{continue}
  if len(moves)>=500{truncated=true;break}
  moves=append(moves,downloadMove{Name:v.Name(),Folder:folder,Destination:rel,Project:isProject,info:info});counts[rel]++
 }
 raw:=make([]byte,16);if _,e=rand.Read(raw);e!=nil{return failure(errors.New("Не удалось создать план"))}
 d.id=hex.EncodeToString(raw);d.expires=now.Add(5*time.Minute);d.moves=moves;d.period=period;d.date=date;d.truncated=truncated
 if !local{return ok(object{"id":d.id,"count":len(moves),"group_count":len(counts),"truncated":truncated,"note":"План готов, названия файлов только в локальном интерфейсе. Перемещение после подтверждения."})}
 return d.planResult()
}
func (d *downloadsManager) planResult()object{return ok(object{"id":d.id,"moves":d.moves,"count":len(d.moves),"organization":d.organization,"period":d.period,"date":d.date,"truncated":d.truncated})}
func (d *downloadsManager) current(id string)object{d.mu.Lock();defer d.mu.Unlock();if id==""||id!=d.id||time.Now().After(d.expires){return failure(errors.New("План устарел"))};return d.planResult()}
func (d *downloadsManager) apply(id string)object{
 d.mu.Lock();defer d.mu.Unlock()
 if id==""||id!=d.id||time.Now().After(d.expires){return failure(errors.New("План устарел. Создай новый"))}
 moves:=d.moves;d.id="";d.moves=nil
 if e:=d.checkRoot();e!=nil{return failure(e)}
 moved,skipped:=0,0
 for _,m:=range moves{
  src:=filepath.Join(d.root,m.Name);dir,e:=d.moveDestination(m.Folder,m.Project);if e!=nil{skipped++;continue};dst:=filepath.Join(dir,m.Name)
  info,e:=os.Lstat(src)
  if e!=nil||!os.SameFile(info,m.info)||info.Size()!=m.info.Size()||!info.ModTime().Equal(m.info.ModTime()){skipped++;continue}
  bundle:=info.IsDir()&&m.Project&&m.Folder=="Home Flow"&&canArchiveHomeFlow(src)
  if !info.Mode().IsRegular()&&!bundle{skipped++;continue}
  if !m.Project&&d.organization!=""{parent:=filepath.Join(d.root,d.organization);if e=os.Mkdir(parent,0755);e!=nil&&!os.IsExist(e){skipped++;continue};st,e:=os.Lstat(parent);if e!=nil||!st.IsDir()||st.Mode()&os.ModeSymlink!=0{skipped++;continue}}
  if e=os.Mkdir(dir,0755);e!=nil&&!os.IsExist(e){skipped++;continue}
  st,e:=os.Lstat(dir);if e!=nil||!st.IsDir()||st.Mode()&os.ModeSymlink!=0{skipped++;continue}
  if bundle{
   if _,e=os.Lstat(dst);!os.IsNotExist(e){skipped++;continue}
   if !canArchiveHomeFlow(src){skipped++;continue}
   // Move only old Home Flow app bundles, never the running or current stable app.
   // -n and a directory target avoid overwriting an existing bundle.
   if e=exec.Command("/bin/mv","-n",src,dir).Run();e!=nil{skipped++;continue}
   after,e:=os.Lstat(dst);_,oldErr:=os.Lstat(src)
   if e!=nil||!os.SameFile(after,info)||!os.IsNotExist(oldErr){skipped++;continue}
   moved++;continue
  }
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

func (d *downloadsManager) moveDestination(folder string,project bool)(string,error){
 if !project{return d.destination(folder)}
 if !validProjectFolder(folder){return "",errors.New("Недопустимое имя проекта")}
 return filepath.Join(d.root,folder),nil
}
func canArchiveHomeFlow(path string)bool{
 if runtime.GOOS!="darwin"||!oldHomeFlowName(filepath.Base(path)){return false}
 // Never relocate the bundle containing this process or any concurrent HomeFlow instance.
 exe,e:=os.Executable();if e!=nil{return false}
 exe,e=filepath.EvalSymlinks(exe);if e!=nil{return false}
 real,e:=filepath.EvalSymlinks(path);if e!=nil||strings.HasPrefix(exe,real+string(os.PathSeparator)){return false}
 for _,part:=range []string{"Contents","Contents/MacOS"}{
  st,e:=os.Lstat(filepath.Join(path,part));if e!=nil||!st.IsDir()||st.Mode()&os.ModeSymlink!=0{return false}
 }
 st,e:=os.Lstat(filepath.Join(path,"Contents","MacOS","HomeFlow"));if e!=nil||!st.Mode().IsRegular(){return false}
 b,e:=exec.Command("/usr/bin/pgrep","-x","HomeFlow").Output()
 if e!=nil{return false}
 ids:=strings.Fields(string(b))
 return len(ids)==1&&ids[0]==strconv.Itoa(os.Getpid())
}
