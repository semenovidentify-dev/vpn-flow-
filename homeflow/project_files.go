package main
import (
 "errors"
 "os"
 "path/filepath"
 "regexp"
 "strconv"
 "strings"
 "unicode"
)
var projectNames=[]struct{name string;aliases []string}{
 {"Home Flow",[]string{"homeflow","хоумфлоу","хомфлоу"}},
 {"SEMENOV.MEDIA",[]string{"semenovmedia","семеновмедиа"}},
 {"Music Flow",[]string{"musicflow","музикфлоу","мьюзикфлоу"}},
 {"VPN Flow",[]string{"vpnflow","впнфлоу"}},
 {"DownloadFlow",[]string{"downloadflow","даунлоадфлоу"}},
 {"PreviewFlow",[]string{"previewflow","превьюфлоу"}},
 {"Market Optica",[]string{"marketoptica","маркетоптика"}},
 {"Ночная сказка",[]string{"ночнаясказка","nochnayaskazka","nightfairytale"}},
}
func projectKey(s string)string{
 s=strings.ReplaceAll(strings.ToLower(s),"ё","е")
 return strings.Map(func(r rune)rune{if unicode.IsLetter(r)||unicode.IsDigit(r){return r};return -1},s)
}
func knownProject(name string)string{
 k:=projectKey(name)
 for _,p:=range projectNames{for _,a:=range p.aliases{if strings.Contains(k,a){return p.name}}}
 return ""
}
func validProjectFolder(s string)bool{
 if s==""||len([]rune(s))>60||strings.HasPrefix(s,".")||strings.Contains(s,"..")||strings.TrimSpace(s)!=s{return false}
 for _,r:=range s{if !unicode.IsLetter(r)&&!unicode.IsDigit(r)&&!strings.ContainsRune(" ._-",r){return false}}
 return len([]rune(projectKey(s)))>=4
}
func requestedProject(q string)(string,error){
 q=strings.TrimSpace(q)
 if q==""{return "",nil}
 if p:=knownProject(q);p!=""{return p,nil}
 if !validProjectFolder(q){return "",errors.New("Укажи название проекта без пути, от 4 букв или цифр")}
 return q,nil
}
func matchesProject(name,project string)bool{
 if knownProject(name)==project{return true}
 return strings.Contains(projectKey(name),projectKey(project))
}
func unsafeDownloadName(name string)bool{
 if strings.HasPrefix(name,"."){return true}
 switch strings.ToLower(filepath.Ext(name)){
 case ".crdownload",".download",".part",".tmp",".pem",".p12",".pfx",".keychain",".env",".command",".sh",".zsh",".bash":return true
 }
 return false
}
var versionName=regexp.MustCompile(`(?i)^(.+?)[ _.-]+(?:v(?:er(?:sion)?)?[ _.-]*)?[0-9]+(?:[._-][0-9]+){0,3}(?:[ _.-]+(?:arm64|apple[ _-]*silicon|release|final|optimized|macos|test|candidate))*$`)
func inferProjectNames(entries []os.DirEntry)map[string]string{
 groups:=map[string][]string{};labels:=map[string]string{}
 for _,v:=range entries{
  if v.IsDir()||unsafeDownloadName(v.Name())||knownProject(v.Name())!=""||downloadFolder(v.Name())==""{continue}
  base:=strings.TrimSuffix(v.Name(),filepath.Ext(v.Name()))
  m:=versionName.FindStringSubmatch(base);if len(m)<2{continue}
  label:=strings.TrimSpace(strings.ReplaceAll(m[1],"_"," "))
  k:=projectKey(label)
  if !validProjectFolder(label)||len([]rune(k))<5{continue}
  switch k{case "screenshot","скриншот","image","photo","img","download","архив","archive","file","файл","document","документ","report","отчет":continue}
  groups[k]=append(groups[k],v.Name());if labels[k]==""{labels[k]=label}
 }
 out:=map[string]string{}
 for k,names:=range groups{if len(names)>=2{for _,n:=range names{out[n]=labels[k]}}}
 folders:=map[string]string{}
 for _,v:=range entries{
  if !v.IsDir()||!validProjectFolder(v.Name())||knownProject(v.Name())!=""{continue}
  key:=projectKey(v.Name())
  if len([]rune(key))<7{continue}
  switch key{case "разобранное","изображения","документы","установщики","архивы","downloads","documents","pictures","projects","screenshots","скриншоты","untitledfolder","новаяпапка":continue}
  folders[key]=v.Name()
 }
 for _,v:=range entries{
  if v.IsDir()||out[v.Name()]!=""||knownProject(v.Name())!=""||downloadFolder(v.Name())==""||unsafeDownloadName(v.Name()){continue}
  key:=projectKey(strings.TrimSuffix(v.Name(),filepath.Ext(v.Name())))
  best:="";for k,label:=range folders{if strings.HasPrefix(key,k)&&len([]rune(k))>len([]rune(projectKey(best))){best=label}}
  if best!=""{out[v.Name()]=best}
 }
 return out
}
var oldBundleName=regexp.MustCompile(`(?i)^Home[ _-]*Flow[ _-]+([0-9]+)\.app$`)
func oldHomeFlowName(s string)bool{
 m:=oldBundleName.FindStringSubmatch(s);if len(m)<2{return false}
 n,e:=strconv.Atoi(m[1]);return e==nil&&n>0&&n<19
}
