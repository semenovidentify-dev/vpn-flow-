package main

import (
 "errors"
 "os"
 "path/filepath"
 "sort"
 "strings"
 "syscall"
)

type downloadItemResult struct {
 Name string `json:"name"`
 Destination string `json:"destination"`
 Status string `json:"status"`
 Category string `json:"-"`
}
type downloadGroupResult struct {
 Category string `json:"category"`
 Moved int `json:"moved"`
 Skipped int `json:"skipped"`
 Unconfirmed int `json:"unconfirmed"`
}
type downloadActualReport struct {
 Moved int `json:"moved"`
 Skipped int `json:"skipped"`
 Unconfirmed int `json:"unconfirmed"`
 Groups []downloadGroupResult `json:"groups"`
 Items []downloadItemResult `json:"items"`
}
func downloadSafeComponent(s string)bool{
 return s!=""&&s!="."&&s!=".."&&filepath.Base(s)==s&&!strings.ContainsAny(s,"/\\\x00")
}
func downloadPublicCategory(m downloadMove)string{
 if m.Project{return "projects"}
 switch m.Folder{
 case "Изображения":return "images"
 case "Документы":return "documents"
 case "Видео":return "video"
 case "Аудио":return "audio"
 case "Архивы":return "archives"
 case "Установщики":return "installers"
 case "Дизайн":return "design"
 default:return "other"
 }
}
func makeDownloadReport(items []downloadItemResult)downloadActualReport{
 r:=downloadActualReport{Items:append([]downloadItemResult{},items...),Groups:[]downloadGroupResult{}}
 groups:=map[string]downloadGroupResult{}
 for _,v:=range items{
  g:=groups[v.Category];g.Category=v.Category
  switch v.Status{
  case "moved":r.Moved++;g.Moved++
  case "unconfirmed":r.Unconfirmed++;g.Unconfirmed++
  default:r.Skipped++;g.Skipped++
  }
  groups[v.Category]=g
 }
 for _,g:=range groups{r.Groups=append(r.Groups,g)}
 sort.Slice(r.Groups,func(i,j int)bool{return r.Groups[i].Category<r.Groups[j].Category})
 return r
}
func (d *downloadsManager) lastReport()object{
 d.mu.Lock();defer d.mu.Unlock()
 if d.actual==nil{return ok(object{"status":"no_report"})}
 r:=d.actual
 return ok(object{"status":"completed","moved":r.Moved,"skipped":r.Skipped,"unconfirmed":r.Unconfirmed,"groups":r.Groups})
}
func (d *downloadsManager) applyOne(m downloadMove)string{
 if !downloadSafeComponent(m.Name)||!downloadSafeComponent(m.Folder){return "invalid_plan"}
 dir,e:=d.moveDestination(m.Folder,m.Project)
 if e!=nil{return "destination_unavailable"}
 rel,e:=filepath.Rel(d.root,dir)
 if e!=nil||rel!=m.Destination{return "plan_changed"}
 parent:=""
 if !m.Project{parent=d.organization}
 if parent!=""&&parent!="Разобранное"{return "invalid_plan"}
 src:=filepath.Join(d.root,m.Name)
 info,e:=os.Lstat(src)
 if e!=nil||m.info==nil||!os.SameFile(info,m.info)||info.Size()!=m.info.Size()||!info.ModTime().Equal(m.info.ModTime()){return "source_changed"}
 bundle:=info.IsDir()&&m.Project&&m.Folder=="Home Flow"&&canArchiveHomeFlow(src)
 if !info.Mode().IsRegular()&&!bundle{return "unsupported_source"}
 moved,e:=nativeDownloadMove(d.root,m.Name,parent,m.Folder,info)
 if e!=nil{
  if moved{return "unconfirmed"}
  if errors.Is(e,syscall.EEXIST)||errors.Is(e,os.ErrExist){return "collision"}
  return "move_failed"
 }
 if !moved{return "unconfirmed"}
 // Revalidate public paths too: directories could have been renamed after opening.
 after,e:=os.Lstat(filepath.Join(dir,m.Name));_,old:=os.Lstat(src)
 if e!=nil||!os.SameFile(info,after)||!os.IsNotExist(old){return "unconfirmed"}
 return "moved"
}
