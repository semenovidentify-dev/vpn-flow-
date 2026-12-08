package main

import (
 "context"
 "errors"
 "strconv"
 "strings"
 "time"
)

type sceneActionIdentity struct{app,bundle,window string}
func validSceneActionIdentity(i sceneActionIdentity)bool{
 if !validUIControlLabel("AXButton",i.app)||!validUIControlLabel("AXButton",i.window)||
    !validUIControlLabel("AXButton",i.bundle)||protectedScreenApp(i.app)||protectedScreenApp(i.window)||protectedScreenApp(i.bundle){return false}
 b:=strings.ToLower(i.bundle)
 for _,p:=range []string{"com.apple.systempreferences","com.apple.security","com.apple.keychain","com.apple.loginwindow","com.apple.terminal","com.apple.password","com.apple.authorization","com.apple.findmy"}{
  if strings.HasPrefix(b,p){return false}
 }
 return true
}
func(s *screenStore) prepareScene(ctx context.Context,id,value string)object{
 return s.selectSceneMode(ctx,id,value,nativeFrontmostPID,true)
}

// Caller holds mu. Metadata is only rendered in the local confirmation UI.
func(s *screenStore) sceneProposalViewLocked(id string)(object,bool){
 l:=s.sceneLease
 if l==nil||l.prepared==nil||id==""||id!=l.id{return nil,false}
 if !time.Now().Before(l.until){return failure(errors.New("Действие устарело")),true}
 l.viewed=true
 return ok(object{"app":l.identity.app,"window":l.identity.window,"label":l.prepared.label,"role":l.prepared.role}),true
}

func(s *screenStore) isSceneProposal(id string)bool{
 s.mu.Lock();defer s.mu.Unlock()
 return id!=""&&s.sceneLease!=nil&&s.sceneLease.prepared!=nil&&s.sceneLease.id==id
}

func(s *screenStore) pressScene(ctx context.Context,id string,observe func(context.Context,string)object)object{
 if !s.operationMu.TryLock(){return failure(errors.New("Другая операция с интерфейсом выполняется"))}
 defer s.operationMu.Unlock()
 if ctx.Err()!=nil{return failure(ctx.Err())}
 s.mu.Lock()
 l:=s.sceneLease
 if id==""||l==nil||l.id!=id||l.prepared==nil||!l.viewed{
  s.mu.Unlock();return failure(errors.New("Нет показанного локального подтверждения"))
 }
 l=s.detachSceneLeaseLocked()
 s.invalidateControlsLocked()
 s.mu.Unlock()
 defer releaseSceneLease(l)
 if !time.Now().Before(l.until)||!validSceneActionIdentity(l.identity)||protectedControl(l.prepared.label){return failure(errors.New("Действие устарело или недоступно"))}
 // The confirmation panel may have focus. Do not activate an application
 // or send global input. Revalidate the original application's AX window.
 check,cancel:=context.WithDeadline(ctx,l.until)
 defer cancel()
 if check.Err()!=nil||!l.binding.matches(check){return failure(errors.New("Исходное окно изменилось"))}
 actual,err:=l.binding.describe(check)
 if err!=nil||actual!=l.identity{return failure(errors.New("Исходное приложение или окно изменилось"))}
 snapshot,err:=l.binding.read(check)
 if err!=nil||check.Err()!=nil{return failure(errors.New("Не удалось повторно прочитать исходное окно"))}
 targets:=sceneTargets(uiStructureResult(snapshot))
 target:=*l.prepared
 if found,exists:=targets[target.id];!exists||found!=target||!l.binding.sameTarget(check,target.id)||!l.binding.matches(check)||check.Err()!=nil{
  return failure(errors.New("Исходный элемент изменился"))
 }
 status,err:=l.binding.press(check,target,l.identity)
 if err!=nil{return failure(err)}
 if status!="press_accepted"{return failure(errors.New("Нажатие не подтверждено; не повторяю"))}
 return finishScreenPress(ctx,strconv.FormatInt(int64(l.pid),10),observe)
}
