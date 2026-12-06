package main

import (
 "context"
 "crypto/rand"
 "encoding/hex"
 "encoding/json"
 "errors"
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "strconv"
 "strings"
 "sync"
 "time"
 "unicode/utf8"
)

type alarm struct {
 ID string `json:"id"`
 Label string `json:"label"`
 At time.Time `json:"at"`
 Scenario string `json:"scenario,omitempty"`
 Status string `json:"status"`
}
type alarmStore struct {
 path string
 mu sync.Mutex
 changed chan struct{}
}
func newAlarmStore(path string)*alarmStore{return &alarmStore{path:path,changed:make(chan struct{},1)}}
func (s *alarmStore) load()([]alarm,error){
 b,e:=os.ReadFile(s.path);if os.IsNotExist(e){return []alarm{},nil};if e!=nil{return nil,e}
 if len(b)>256<<10{return nil,errors.New("Файл будильников слишком велик")}
 var a []alarm;if json.Unmarshal(b,&a)!=nil{return nil,errors.New("Файл будильников повреждён; не перезаписываю")};return a,nil
}
func (s *alarmStore) save(a []alarm)error{
 b,e:=json.MarshalIndent(a,"","  ");if e!=nil{return e}
 if e=os.MkdirAll(filepath.Dir(s.path),0700);e!=nil{return e}
 f,e:=os.CreateTemp(filepath.Dir(s.path),".alarms-");if e!=nil{return e};defer os.Remove(f.Name())
 if _,e=f.Write(b);e!=nil{f.Close();return e};if e=f.Close();e!=nil{return e};return os.Rename(f.Name(),s.path)
}
func (s *alarmStore) signal(){select{case s.changed<-struct{}{}:default:}}
func parseAlarmTime(value string,now time.Time)(time.Time,error){
 if len(value)==5{
  t,e:=time.ParseInLocation("15:04",value,now.Location());if e!=nil{return time.Time{},e}
  v:=time.Date(now.Year(),now.Month(),now.Day(),t.Hour(),t.Minute(),0,0,now.Location())
  if !v.After(now){v=v.AddDate(0,0,1)}
  if v.Hour()!=t.Hour()||v.Minute()!=t.Minute(){return time.Time{},errors.New("Локальное время недоступно из-за перевода часов")}
  return v,nil
 }
 t,e:=time.ParseInLocation("2006-01-02T15:04",value,now.Location())
 if e!=nil||!t.After(now)||t.Format("2006-01-02T15:04")!=value{return time.Time{},errors.New("Укажи будущие дату и время по местному времени Mac")}
 return t,nil
}
func (s *alarmStore) command(args map[string]string,now time.Time)object{
 s.mu.Lock();defer s.mu.Unlock()
 a,e:=s.load();if e!=nil{return failure(e)}
 switch args["action"]{
 case "list":return ok(object{"alarms":a})
 case "cancel":
  for i:=range a{if a[i].ID==args["id"]&&a[i].Status=="scheduled"{a[i].Status="cancelled";if e=s.save(a);e!=nil{return failure(e)};s.signal();return ok(object{"cancelled":true,"id":a[i].ID})}}
  return failure(errors.New("Активный будильник с таким идентификатором не найден"))
 case "timer","set":
  label:=strings.TrimSpace(args["label"]);scenario:=strings.TrimSpace(args["scenario"])
  if utf8.RuneCountInString(label)>100||utf8.RuneCountInString(scenario)>80{return failure(errors.New("Слишком длинное название"))}
  var at time.Time
  if args["action"]=="timer"{
   n,e:=strconv.Atoi(args["minutes"]);if e!=nil||n<1||n>10080{return failure(errors.New("Таймер от 1 до 10080 минут"))};at=now.Add(time.Duration(n)*time.Minute)
   if label==""{label="Таймер"}
  }else{
   at,e=parseAlarmTime(args["at"],now);if e!=nil{return failure(errors.New("Укажи время HH:mm или будущие YYYY-MM-DDTHH:mm"))};if label==""{label="Будильник"}
  }
  if at.After(now.AddDate(1,0,0)){return failure(errors.New("Будильник не более чем на год вперёд"))}
  // Keep active schedules and at most 50 recent nonactive records.
  for len(a)>=100{idx:=-1;for i,x:=range a{if x.Status!="scheduled"&&x.Status!="dispatching"{idx=i;break}};if idx<0{return failure(errors.New("Лимит 100 активных будильников"))};a=append(a[:idx],a[idx+1:]...)}
  id:=make([]byte,12);if _,e=rand.Read(id);e!=nil{return failure(e)}
  v:=alarm{ID:hex.EncodeToString(id),Label:label,At:at,Scenario:scenario,Status:"scheduled"};a=append(a,v)
  if e=s.save(a);e!=nil{return failure(e)};s.signal()
  return ok(object{"alarm":v,"note":"Сработает при запущенном Home Flow на бодрствующем Mac; время локальное"})
 default:return failure(errors.New("Неизвестная операция будильника"))
 }
}
// Claim before side effects: no automatic replay if a process crashes after dispatch.
func (s *alarmStore) claimDue(now time.Time)(*alarm,time.Time,error){
 s.mu.Lock();defer s.mu.Unlock()
 a,e:=s.load();if e!=nil{return nil,time.Time{},e}
 dirty:=false;idx:=-1;var next time.Time
 for i:=range a{
  if a[i].Status!="scheduled"{continue}
  if !a[i].At.After(now){
   if now.Sub(a[i].At)>5*time.Minute{a[i].Status="missed";dirty=true;continue}
   if idx<0||a[i].At.Before(a[idx].At){idx=i};continue
  }
  if next.IsZero()||a[i].At.Before(next){next=a[i].At}
 }
 if idx>=0{a[idx].Status="dispatching";dirty=true}
 if dirty{if e=s.save(a);e!=nil{return nil,next,e}}
 if idx>=0{return &a[idx],next,nil};return nil,next,nil
}
func (s *alarmStore) finish(id,status string){
 s.mu.Lock();defer s.mu.Unlock()
 a,e:=s.load();if e!=nil{return};for i:=range a{if a[i].ID==id&&a[i].Status=="dispatching"{a[i].Status=status;_ = s.save(a);return}}
}
func (s *alarmStore) recoverDispatch(){
 s.mu.Lock();defer s.mu.Unlock()
 a,e:=s.load();if e!=nil{return};dirty:=false;for i:=range a{if a[i].Status=="dispatching"{a[i].Status="unknown";dirty=true}};if dirty{_ = s.save(a)}
}
func (s *alarmStore) loop(ctx context.Context,run func(context.Context,alarm) error){
 s.recoverDispatch()
 for ctx.Err()==nil{
  a,next,e:=s.claimDue(time.Now())
  if e==nil&&a!=nil{
   fire,cancel:=context.WithTimeout(ctx,60*time.Second);err:=run(fire,*a);cancel()
   status:="fired";if err!=nil{status="failed"};s.finish(a.ID,status);continue
  }
  delay:=30*time.Second
  if e==nil&&!next.IsZero(){if d:=time.Until(next);d<delay{delay=d};if delay<time.Millisecond{delay=time.Millisecond}}
  t:=time.NewTimer(delay)
  select{case <-ctx.Done():case <-s.changed:case <-t.C:}
  t.Stop()
 }
}
func ringAlarm(ctx context.Context)error{
 if runtime.GOOS!="darwin"{return errors.New("Требуется macOS")}
 for i:=0;i<3;i++{if e:=exec.CommandContext(ctx,"/usr/bin/afplay","/System/Library/Sounds/Glass.aiff").Run();e!=nil{return e}}
 return nil
}
