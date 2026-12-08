package main

import (
 "context"
 "errors"
 "strconv"
 "time"
)

// A lease owns a retained AX window and local element references. Its scope is
// the most recent semantic observation. No input event is emitted here.
const sceneSelectionTTL=25*time.Second
type sceneTarget struct { id int; role,label string }
type sceneLease struct {
 id string
 pid int32
 until time.Time
 binding sceneWindowBinding
 targets map[int]sceneTarget
 timer *time.Timer
 prepared *sceneTarget
 identity sceneActionIdentity
 viewed bool
}

// All access to the lease pointer is under s.mu. A detached lease has
// exactly one owner; timer callbacks cannot release an in-flight binding.
func(s *screenStore) detachSceneLeaseLocked()*sceneLease{
 lease:=s.sceneLease
 s.sceneLease=nil
 if lease!=nil&&lease.timer!=nil{lease.timer.Stop()}
 return lease
}
func releaseSceneLease(lease *sceneLease){
 if lease!=nil&&lease.binding.release!=nil{lease.binding.release()}
}
func(s *screenStore) clearSceneLease(){
 s.mu.Lock();lease:=s.detachSceneLeaseLocked();s.mu.Unlock()
 releaseSceneLease(lease)
}

func sceneTargets(semantic object)map[int]sceneTarget{
 if semantic["ok"]!=true||semantic["status"]!="ui_structure_read"{return nil}
 tree,okTree:=semantic["tree"].([]object)
 ids,okIDs:=semantic["press_candidates"].([]int)
 if !okTree||!okIDs||len(tree)>uiStructureMaxNodes{return nil}
 targets:=map[int]sceneTarget{}
 for _,id:=range ids{
  if id<0||id>=len(tree){return nil}
  n:=tree[id]
  role,_:=n["role"].(string);label,_:=n["label"].(string)
  if n["id"]!=id||!validUIControlLabel(role,label)||protectedControl(label){return nil}
  targets[id]=sceneTarget{id,role,label}
 }
 return targets
}

// Called only at the successful end of an observation, with operationMu
// held. Ownership of the native binding transfers on a nonempty ID.
func(s *screenStore) storeSceneLease(pid int32,b sceneWindowBinding,semantic object)string{
 targets:=sceneTargets(semantic)
 if pid<=0||len(targets)==0||b.release==nil||b.read==nil||b.matches==nil||b.sameTarget==nil{return ""}
 id:=screenID();if id==""{return ""}
 lease:=&sceneLease{id:id,pid:pid,until:time.Now().Add(sceneSelectionTTL),binding:b,targets:targets}
 s.attachSceneLease(lease)
 return id
}

func(s *screenStore) attachSceneLease(lease *sceneLease){
 s.mu.Lock()
 old:=s.detachSceneLeaseLocked()
 s.sceneLease=lease
 timerID:=lease.id
 lease.timer=time.AfterFunc(time.Until(lease.until),func(){
  s.mu.Lock()
  var expired *sceneLease
  if s.sceneLease==lease&&lease.id==timerID{expired=s.detachSceneLeaseLocked()}
  s.mu.Unlock()
  releaseSceneLease(expired)
 })
 s.mu.Unlock()
 releaseSceneLease(old)
}

func(s *screenStore) selectScene(ctx context.Context,id,value string)object{
 return s.selectSceneWith(ctx,id,value,nativeFrontmostPID)
}
func(s *screenStore) selectSceneWith(ctx context.Context,id,value string,frontmost func()int32)object{
 return s.selectSceneMode(ctx,id,value,frontmost,false)
}
func(s *screenStore) selectSceneMode(ctx context.Context,id,value string,frontmost func()int32,prepare bool)object{
 if !s.operationMu.TryLock(){return failure(errors.New("Другая операция с интерфейсом выполняется"))}
 defer s.operationMu.Unlock()
 ctx,cancel:=context.WithTimeout(ctx,5*time.Second);defer cancel()
 if ctx.Err()!=nil{return failure(ctx.Err())}
 index,e:=strconv.Atoi(value)
 if e!=nil||index<0||index>=uiStructureMaxNodes||strconv.Itoa(index)!=value{return failure(errors.New("Некорректный номер элемента"))}
 s.mu.Lock()
 if id==""||s.sceneLease==nil||id!=s.sceneLease.id||s.sceneLease.prepared!=nil{s.mu.Unlock();return failure(errors.New("Наблюдение устарело"))}
 lease:=s.detachSceneLeaseLocked()
 s.mu.Unlock()
 transferred:=false
 defer func(){if !transferred{releaseSceneLease(lease)}}()
 wanted,exists:=lease.targets[index]
 if !exists||!time.Now().Before(lease.until){return failure(errors.New("Элемент недоступен или наблюдение устарело"))}
 current:=func()bool{return ctx.Err()==nil&&time.Now().Before(lease.until)&&frontmost()==lease.pid&&ctx.Err()==nil&&lease.binding.matches(ctx)&&ctx.Err()==nil}
 if !current(){return failure(errors.New("Исходное окно изменилось"))}
 tree,err:=lease.binding.read(ctx)
 if err!=nil||!current(){return failure(errors.New("Не удалось повторно проверить окно"))}
 fresh:=sceneTargets(uiStructureResult(tree))
 if actual,exists:=fresh[index];!exists||actual!=wanted{return failure(errors.New("Выбранный элемент изменился или неоднозначен"))}
 if !lease.binding.sameTarget(ctx,index)||!current(){return failure(errors.New("Нативный объект элемента изменился или недоступен"))}
 if prepare{
  if lease.binding.describe==nil||lease.binding.press==nil{return failure(errors.New("Нативный исполнитель недоступен"))}
  identity,err:=lease.binding.describe(ctx)
  if err!=nil||!validSceneActionIdentity(identity)||!current(){return failure(errors.New("Исходное приложение или окно недоступно для подтверждения"))}
  proposal:=screenID();if proposal==""{return failure(errors.New("Не удалось создать подтверждение"))}
  lease.id=proposal;lease.prepared=&wanted;lease.identity=identity
  lease.until=time.Now().Add(sceneSelectionTTL)
  s.attachSceneLease(lease);transferred=true
  return ok(object{"id":proposal,"status":"confirmation_required","note":"Нативная цель проверена. Покажи локальный запрос подтверждения; нажатие ещё не выполнено."})
 }
 return ok(object{"status":"scene_target_verified","role":wanted.role,"label":wanted.label,
  "native_identity_verified":true,"action_executed":false,"note":"Нативная AX-идентичность элемента повторно проверена в исходном окне. Нажатие не выполнялось."})
}
