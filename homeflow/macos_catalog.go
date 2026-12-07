package main

import (
 "context"
 "encoding/json"
 "errors"
 "io/fs"
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "strings"
 "time"
 "unicode"
)

type installedMacApp struct { Name, ID, Path string }
var errAppAmbiguous=errors.New("Найдено несколько приложений. Уточни название")
var errAppNotFound=errors.New("Не удалось однозначно найти установленное приложение")
var errAppCatalogIncomplete=errors.New("Поиск приложений не завершён; не выбираю приложение наугад")

func appKey(s string)string{
 return strings.Join(strings.Fields(strings.Map(func(r rune)rune{if r=='ё'||r=='Ё'{return 'е'};return unicode.ToLower(r)},s))," ")
}
func appQuery(s string)bool{
 return strings.TrimSpace(s)!=""&&len([]rune(s))<=100&&!strings.ContainsAny(s,"/\\;\x00\r\n")
}
func appNames(s string)map[string]bool{
 q:=appKey(s)
 names:=map[string]bool{q:true}
 for _,a:=range macApps[q]{names[appKey(a)]=true}
 aliases:=map[string]string{"фриформ":"freeform","фри форм":"freeform","заметки":"notes","системные настройки":"system settings","настройки":"system settings","календарь":"calendar","калькулятор":"calculator","файндер":"finder","терминал":"terminal","фотошоп":"photoshop","хром":"google chrome","сафари":"safari","телеграм":"telegram","фигма":"figma"}
 if a:=aliases[q];a!=""{names[a]=true;if apps:=macApps[a];len(apps)>0{for _,n:=range apps{names[appKey(n)]=true}}}
 return names
}
func validBundleID(s string)bool{
 if len(s)<3||len(s)>200||!strings.Contains(s,"."){return false}
 for _,c:=range s{if !((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='.'||c=='-'){return false}}
 return true
}
func readInstalledMacApp(ctx context.Context,path string)(installedMacApp,error){
 p:=filepath.Join(path,"Contents","Info.plist")
 real,e:=filepath.EvalSymlinks(p)
 if e!=nil||real!=p{return installedMacApp{},errAppNotFound}
 st,e:=os.Lstat(p);if e!=nil||!st.Mode().IsRegular()||st.Size()>1<<20{return installedMacApp{},errAppNotFound}
 b,e:=exec.CommandContext(ctx,"/usr/bin/plutil","-convert","json","-o","-",p).Output()
 if e!=nil||len(b)>2<<20{return installedMacApp{},errAppNotFound}
 var v struct{ID string `json:"CFBundleIdentifier"`;Name string `json:"CFBundleName"`;Display string `json:"CFBundleDisplayName"`}
 if json.Unmarshal(b,&v)!=nil||!validBundleID(v.ID){return installedMacApp{},errAppNotFound}
 name:=v.Display;if name==""{name=v.Name};if name==""{name=strings.TrimSuffix(filepath.Base(path),".app")}
 return installedMacApp{Name:name,ID:v.ID,Path:path},nil
}

// Search only trusted, host-configured roots. Candidate basenames are examined
// first; no path/argument from the model is ever executed. Do not silently
// choose a candidate if enumeration is incomplete or ambiguous.
func discoverMacApp(ctx context.Context,query string,roots []string,read func(context.Context,string)(installedMacApp,error))(installedMacApp,error){
 if !appQuery(query)||read==nil{return installedMacApp{},errAppNotFound}
 names:=appNames(query);paths:=[]string{};seen:=map[string]bool{}
 visited:=0;partial:=false
 for _,root:=range roots{
  real,e:=filepath.EvalSymlinks(root)
  if os.IsNotExist(e){continue};if e!=nil||!filepath.IsAbs(real){partial=true;continue}
  e=filepath.WalkDir(real,func(p string,d fs.DirEntry,e error)error{
   if ctx.Err()!=nil{return ctx.Err()}
   if e!=nil{partial=true;return nil}
   if p==real{return nil}
   visited++;if visited>10000{return errors.New("catalog limit")}
   if !d.IsDir()||d.Type()&os.ModeSymlink!=0{return nil}
   if strings.HasPrefix(d.Name(),"."){return filepath.SkipDir}
   if strings.EqualFold(filepath.Ext(p),".app"){
    if !seen[p]{paths=append(paths,p);seen[p]=true};return filepath.SkipDir
   }
   rel,_:=filepath.Rel(real,p);if strings.Count(rel,string(os.PathSeparator))>=2{return filepath.SkipDir}
   return nil
  })
  if e!=nil{partial=true}
 }
 if ctx.Err()!=nil{return installedMacApp{},ctx.Err()}
 // Exact basename and explicit aliases. A second bounded metadata pass is
 // needed for display names/bundle identifiers whose filenames differ.
 candidates:=[]installedMacApp{}
 for _,p:=range paths{
  if !names[appKey(strings.TrimSuffix(filepath.Base(p),filepath.Ext(p)))]{continue}
  a,e:=read(ctx,p);if e!=nil||a.Path!=p||!validBundleID(a.ID){partial=true;continue}
  candidates=append(candidates,a)
 }
 if len(candidates)>1{return installedMacApp{},errAppAmbiguous}
 if len(candidates)==1&&!partial{return candidates[0],nil}
 if partial{return installedMacApp{},errAppCatalogIncomplete}
 // Bound total subprocess work; report incomplete search, not an invented match.
 if len(paths)>120{return installedMacApp{},errAppCatalogIncomplete}
 for _,p:=range paths{
  if ctx.Err()!=nil{return installedMacApp{},ctx.Err()}
  a,e:=read(ctx,p);if e!=nil||a.Path!=p||!validBundleID(a.ID){partial=true;continue}
  if names[appKey(a.Name)]||names[appKey(a.ID)]{candidates=append(candidates,a)}
 }
 if len(candidates)>1{return installedMacApp{},errAppAmbiguous}
 if len(candidates)==1&&!partial{return candidates[0],nil}
 if partial{return installedMacApp{},errAppCatalogIncomplete}
 return installedMacApp{},errAppNotFound
}
func launchInstalledMacApp(ctx context.Context,name string)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 if !appQuery(name){return failure(errAppNotFound)}
 home,e:=os.UserHomeDir();if e!=nil{return failure(errAppNotFound)}
 // Finder is a fixed system bundle outside the standard applications roots.
 var a installedMacApp
 if appNames(name)["finder"]{
  a,e=readInstalledMacApp(ctx,"/System/Library/CoreServices/Finder.app")
 }else{
  search,cancel:=context.WithTimeout(ctx,6*time.Second)
  a,e=discoverMacApp(search,name,[]string{"/System/Applications","/Applications",filepath.Join(home,"Applications")},readInstalledMacApp)
  cancel()
 }
 if e!=nil{
  // Preserve the established fixed alias for apps not present as ordinary bundles
  // in the complete scan (e.g. a system-managed alias). Never bypass ambiguity
  // or an incomplete catalogue. Legacy status remains launch_accepted.
  if errors.Is(e,errAppNotFound)&&len(macApps[appKey(name)])>0{return launchMac(ctx,appKey(name),openMac)}
  return failure(e)
 }
 real,e:=filepath.EvalSymlinks(a.Path);if e!=nil||real!=a.Path{return failure(errAppNotFound)}
 // Revalidate metadata immediately before open; never accept arbitrary paths.
 fresh,e:=readInstalledMacApp(ctx,a.Path);if e!=nil||fresh.ID!=a.ID{return failure(errAppNotFound)}
 if e=exec.CommandContext(ctx,"/usr/bin/open","-a",a.Path).Run();e!=nil{return failure(errors.New("Не удалось открыть приложение"))}
 deadline:=time.Now().Add(2500*time.Millisecond)
 for ctx.Err()==nil&&time.Now().Before(deadline){
  pid:=nativeFrontmostPID()
  if pid>0&&nativeAppBundleID(pid)==a.ID&&nativeAppBundlePath(pid)==a.Path&&nativeFrontmostPID()==pid{
   return ok(object{"app":a.Name,"requested_app":name,"status":"launched"})
  }
  select{case <-ctx.Done():case <-time.After(100*time.Millisecond):}
 }
 return ok(object{"app":a.Name,"status":"launch_accepted"})
}
func openStandardMacFolder(ctx context.Context,folder string)object{
 if runtime.GOOS!="darwin"{return failure(errors.New("Требуется macOS"))}
 names:=map[string]string{"downloads":"Downloads","загрузки":"Downloads","documents":"Documents","документы":"Documents","desktop":"Desktop","рабочий стол":"Desktop","pictures":"Pictures","изображения":"Pictures","music":"Music","музыка":"Music","movies":"Movies","видео":"Movies","home":"","домашняя папка":""}
 base,okFolder:=names[appKey(folder)];if !okFolder{return failure(errors.New("Укажи стандартную папку Finder"))}
 home,e:=os.UserHomeDir();if e!=nil{return failure(errors.New("Домашняя папка недоступна"))}
 p:=filepath.Join(home,base)
 st,e:=os.Stat(p);if e!=nil||!st.IsDir(){return failure(errors.New("Папка недоступна"))}
 if e=exec.CommandContext(ctx,"/usr/bin/open","-a","Finder",p).Run();e!=nil{return failure(errors.New("Finder не открыл папку"))}
 // open exit status is not proof of the actual Finder window URL.
 return ok(object{"status":"open_accepted","folder":appKey(folder)})
}
