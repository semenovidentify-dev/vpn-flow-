package main

import (
 "context"
 "crypto/rand"
 "crypto/sha256"
 "encoding/hex"
 "errors"
 "io"
 "io/fs"
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "sort"
 "strings"
 "sync"
 "time"
 "unicode"
)

const fileScanMaxEntries=6000
const fileScanMaxResults=100
const fileScanMaxCandidates=500
const fileScanMaxFileBytes int64=128<<20
const fileScanMaxHashBytes int64=512<<20

type fileScanRoot struct{ Label, Path string }
type fileScanItem struct {
 Name string `json:"name"`
 Relative string `json:"relative"`
 Scope string `json:"scope"`
 Size int64 `json:"size"`
 Group int `json:"group,omitempty"`
 HardLink bool `json:"hard_link,omitempty"`
 path, root string
 info os.FileInfo
}
type fileScanReport struct{
 ID string `json:"id"`
 Kind string `json:"kind"`
 Items []fileScanItem `json:"items"`
 Partial bool `json:"partial"`
 Scanned int `json:"scanned"`
 Skipped int `json:"skipped"`
 Groups int `json:"groups"`
 DistinctExtra int `json:"distinct_extra"`
 HashBytes int64 `json:"hash_bytes"`
 until time.Time
}
type fileScanStore struct{
 running sync.Mutex
 mu sync.Mutex
 last fileScanReport
}
func fileScanRoots(home,scope string)([]fileScanRoot,error){
 if !filepath.IsAbs(home){return nil,errors.New("Домашняя папка недоступна")}
 scope=strings.ToLower(strings.TrimSpace(scope));if scope==""{scope="downloads"}
 known:=[]fileScanRoot{{"downloads",filepath.Join(home,"Downloads")},{"documents",filepath.Join(home,"Documents")},{"desktop",filepath.Join(home,"Desktop")}}
 if scope=="all"{return known,nil}
 for _,r:=range known{if r.Label==scope{return []fileScanRoot{r},nil}}
 return nil,errors.New("Укажи Downloads, Documents, Desktop или all")
}
func fileScanQuery(q string)string{
 for _,r:=range q{if unicode.IsControl(r)||unicode.In(r,unicode.Cf,unicode.Zl,unicode.Zp){return ""}}
 q=strings.TrimSpace(q)
 if len([]rune(q))<2||len([]rune(q))>180||strings.ContainsAny(q,"/\\"){return ""}
 return appKey(q)
}
func scanPrivateName(name string)bool{
 if strings.HasPrefix(name,".")||unsafeDownloadName(name){return true}
 switch strings.ToLower(filepath.Ext(name)){
 case ".key",".kdbx",".mobileprovision",".p8",".cer",".crt",".icloud",".db",".sqlite",".sqlite3":return true
 }
 n:=strings.ToLower(name)
 return strings.Contains(n,"password")||strings.Contains(n,"credential")||strings.Contains(n,"secret")
}
func scanSkipDir(name string)bool{
 if strings.HasPrefix(name,"."){return true}
 switch strings.ToLower(filepath.Ext(name)){
 case ".app",".bundle",".framework",".pkg",".photoslibrary",".photolibrary",".xcodeproj",".xcworkspace",".rtfd":return true
 }
 switch strings.ToLower(name){case "node_modules","vendor","__pycache__":return true}
 return false
}
func scanInside(root,p string)bool{
 rel,e:=filepath.Rel(root,p)
 return e==nil&&rel!="."&&rel!=".."&&!strings.HasPrefix(rel,".."+string(os.PathSeparator))&&!filepath.IsAbs(rel)
}
func scanValidItem(item fileScanItem)bool{
 // Fail closed on renamed paths, symlinks or a different inode.
 real,e:=filepath.EvalSymlinks(item.path)
 if e!=nil||real!=item.path||!scanInside(item.root,real){return false}
 st,e:=os.Lstat(real)
 return e==nil&&st.Mode().IsRegular()&&item.info!=nil&&os.SameFile(st,item.info)&&st.Size()==item.info.Size()&&st.ModTime().Equal(item.info.ModTime())
}
func scanHash(ctx context.Context,item fileScanItem)(string,int64,error){
 if ctx.Err()!=nil{return "",0,ctx.Err()}
 if !scanValidItem(item){return "",0,errors.New("changed")}
 f,e:=openScanFile(item.path);if e!=nil{return "",0,e};defer f.Close()
 st,e:=f.Stat()
 if e!=nil||!st.Mode().IsRegular()||!os.SameFile(st,item.info)||st.Size()!=item.Size||!st.ModTime().Equal(item.info.ModTime()){return "",0,errors.New("changed")}
 h:=sha256.New();buf:=make([]byte,64<<10);var total int64
 for {
  if ctx.Err()!=nil{return "",total,ctx.Err()}
  n,e:=f.Read(buf)
  if n>0{
   total+=int64(n);if total>item.Size{return "",total,errors.New("grew during scan")}
   _,_=h.Write(buf[:n])
  }
  if e==io.EOF{break};if e!=nil{return "",total,e}
 }
 if total!=item.Size||!scanValidItem(item){return "",total,errors.New("changed")}
 return hex.EncodeToString(h.Sum(nil)),total,nil
}
func scanFiles(ctx context.Context,roots []fileScanRoot,kind,query string)fileScanReport{
 r:=fileScanReport{Kind:kind,Items:[]fileScanItem{}}
 candidates:=[]fileScanItem{}
 stop:=false
 for _,scope:=range roots{
  if stop||ctx.Err()!=nil{r.Partial=true;break}
  st,e:=os.Lstat(scope.Path);if e!=nil||!st.IsDir()||st.Mode()&os.ModeSymlink!=0{r.Partial=true;r.Skipped++;continue}
  root,e:=filepath.EvalSymlinks(scope.Path);if e!=nil||!filepath.IsAbs(root){r.Partial=true;r.Skipped++;continue}
  e=filepath.WalkDir(root,func(p string,d fs.DirEntry,e error)error{
   if ctx.Err()!=nil||r.Scanned>=fileScanMaxEntries{stop=true;r.Partial=true;return fs.SkipAll}
   if e!=nil{r.Partial=true;r.Skipped++;return nil}
   if p==root{return nil};r.Scanned++
   if d.Type()&os.ModeSymlink!=0{r.Skipped++;return nil}
   if d.IsDir(){if scanSkipDir(d.Name()){r.Skipped++;return filepath.SkipDir};return nil}
   if scanPrivateName(d.Name()){r.Skipped++;return nil}
   if kind=="search"&&!strings.Contains(appKey(d.Name()),query){return nil}
   info,e:=d.Info();if e!=nil||!info.Mode().IsRegular(){r.Skipped++;return nil}
   rel,e:=filepath.Rel(root,p);if e!=nil||!scanInside(root,p){r.Partial=true;r.Skipped++;return nil}
   v:=fileScanItem{Name:d.Name(),Relative:rel,Scope:scope.Label,Size:info.Size(),path:p,root:root,info:info}
   if !scanValidItem(v){r.Partial=true;r.Skipped++;return nil}
   if kind=="search"{
    if len(r.Items)>=fileScanMaxResults{stop=true;r.Partial=true;return fs.SkipAll}
    r.Items=append(r.Items,v)
   }else{
    if v.Size==0||v.Size>fileScanMaxFileBytes{r.Skipped++;if v.Size>fileScanMaxFileBytes{r.Partial=true};return nil}
    if len(candidates)>=fileScanMaxCandidates{stop=true;r.Partial=true;return fs.SkipAll}
    candidates=append(candidates,v)
   }
   return nil
  })
  if e!=nil{r.Partial=true;r.Skipped++}
 }
 if kind=="search"{
  sort.SliceStable(r.Items,func(i,j int)bool{
   a,b:=r.Items[i],r.Items[j];ae,be:=appKey(a.Name)==query,appKey(b.Name)==query
   if ae!=be{return ae};if a.Scope!=b.Scope{return a.Scope<b.Scope};return a.Relative<b.Relative
  })
  return r
 }
 // Group by size first, then hash one representative of each inode.
 // A hard link is not an independent extra copy.
 sizes:=map[int64][]fileScanItem{}
 for _,v:=range candidates{sizes[v.Size]=append(sizes[v.Size],v)}
 keys:=make([]int64,0,len(sizes));for k:=range sizes{keys=append(keys,k)}
 sort.Slice(keys,func(i,j int)bool{return keys[i]<keys[j]})
 for _,size:=range keys{
  vs:=sizes[size];if len(vs)<2{continue}
  if ctx.Err()!=nil{r.Partial=true;break}
  type inodeGroup struct{ rep fileScanItem; aliases []fileScanItem }
  inodes:=[]inodeGroup{}
  for _,v:=range vs{
   found:=-1
   for i,g:=range inodes{if os.SameFile(v.info,g.rep.info){found=i;break}}
   if found>=0{v.HardLink=true;inodes[found].aliases=append(inodes[found].aliases,v)}else{inodes=append(inodes,inodeGroup{rep:v})}
  }
  hashes:=map[string][]inodeGroup{}
  for _,g:=range inodes{
   if ctx.Err()!=nil||size>fileScanMaxHashBytes-r.HashBytes{r.Partial=true;break}
   digest,n,e:=scanHash(ctx,g.rep);r.HashBytes+=n
   if e!=nil{r.Partial=true;r.Skipped++;continue}
   hashes[digest]=append(hashes[digest],g)
  }
  digests:=make([]string,0,len(hashes));for k:=range hashes{digests=append(digests,k)};sort.Strings(digests)
  for _,digest:=range digests{
   gs:=hashes[digest];valid:=[]fileScanItem{};distinct:=0
   for _,g:=range gs{
    if !scanValidItem(g.rep){r.Partial=true;r.Skipped++;continue}
    valid=append(valid,g.rep);distinct++
    for _,v:=range g.aliases{if scanValidItem(v){valid=append(valid,v)}else{r.Partial=true;r.Skipped++}}
   }
   if len(valid)<2{continue}
   if len(r.Items)+len(valid)>fileScanMaxResults{r.Partial=true;return r}
   r.Groups++;r.DistinctExtra+=distinct-1
   for _,v:=range valid{v.Group=r.Groups;r.Items=append(r.Items,v)}
  }
 }
 return r
}
func (s *fileScanStore) run(ctx context.Context,kind,scope,query string)object{
 if kind!="search"&&kind!="duplicates"{return failure(errors.New("Неизвестный вид поиска"))}
 if kind=="search"{query=fileScanQuery(query);if query==""{return failure(errors.New("Укажи имя файла, не путь"))}}
 if !s.running.TryLock(){return failure(errors.New("Поиск уже выполняется"))};defer s.running.Unlock()
 home,e:=os.UserHomeDir();if e!=nil{return failure(errors.New("Домашняя папка недоступна"))}
 roots,e:=fileScanRoots(home,scope);if e!=nil{return failure(e)}
 ctx,cancel:=context.WithTimeout(ctx,12*time.Second);defer cancel()
 report:=scanFiles(ctx,roots,kind,query)
 raw:=make([]byte,16);if _,e=rand.Read(raw);e!=nil{return failure(errors.New("Не удалось создать отчёт"))}
 report.ID=hex.EncodeToString(raw);report.until=time.Now().Add(10*time.Minute)
 s.mu.Lock();s.last=report;s.mu.Unlock()
 // Model sees counts only; filenames, paths, hashes and local details are omitted.
 return ok(object{"status":"report_ready","id":report.ID,"kind":kind,"count":len(report.Items),"groups":report.Groups,"distinct_extra":report.DistinctExtra,"partial":report.Partial,"scanned":report.Scanned,"skipped":report.Skipped,"note":"Подробности только в локальной панели. Ничего не удалено. Совпадения не означают гарантированно освобождаемое место."})
}
func (s *fileScanStore) report(id string)object{
 s.mu.Lock();defer s.mu.Unlock()
 if id==""||id!=s.last.ID||time.Now().After(s.last.until){return failure(errors.New("Отчёт устарел"))}
 return ok(object{"report":s.last})
}
func (s *fileScanStore) reveal(ctx context.Context,id string,index int)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 s.mu.Lock()
 if id==""||id!=s.last.ID||time.Now().After(s.last.until)||index<0||index>=len(s.last.Items){s.mu.Unlock();return failure(errors.New("Результат устарел"))}
 item:=s.last.Items[index];s.mu.Unlock()
 if !scanValidItem(item){return failure(errors.New("Файл изменился. Выполни поиск заново"))}
 if e:=exec.CommandContext(ctx,"/usr/bin/open","-R",item.path).Run();e!=nil{return failure(errors.New("Finder не открыл результат"))}
 return ok(object{"status":"reveal_accepted"})
}
