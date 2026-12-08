package main

import (
 "context"
 "errors"
 "strconv"
 "time"
)

// A scene is a short-lived observation, not an authorization to act.
// AX IDs belong only to the tree. Screenshot IDs belong to the existing
// local preview/explicit-consent flow. Never embed screenshot bytes here.
var errSceneWindowChanged=errors.New("Исходное окно изменилось при чтении структуры")

// The binding owns a retained native root and bounded element references.
// A successful semantic lease may transfer ownership until selection or expiry.
type sceneWindowBinding struct {
 matches func(context.Context)bool
 read func(context.Context)(uiStructure,error)
 sameTarget func(context.Context,int)bool
 describe func(context.Context)(sceneActionIdentity,error)
 press func(context.Context,sceneTarget,sceneActionIdentity)(string,error)
 adjust func(context.Context,sceneTarget,sceneActionIdentity,string)(string,error)
 release func()
}
type sceneDependencies struct {
 frontmost func() int32
 windowGuard func(context.Context,int32)(sceneWindowBinding,error)
 capture func(context.Context)object
 discard func(string)
 publish func(int32,sceneWindowBinding,object)string
}

func observeScreenScene(ctx context.Context, withImage bool, d sceneDependencies) object {
 ctx,cancel:=context.WithTimeout(ctx,10*time.Second)
 defer cancel()
 if err:=ctx.Err();err!=nil{return failure(err)}
 pid:=d.frontmost()
 if pid<=0{return failure(errors.New("Активное приложение не определено"))}
 if err:=ctx.Err();err!=nil{return failure(err)}
 binding,guardErr:=d.windowGuard(ctx,pid)
 bound:=guardErr==nil&&binding.matches!=nil&&binding.read!=nil&&binding.release!=nil
 transferred:=false
 if binding.release!=nil{defer func(){if !transferred{binding.release()}}()}
 if !bound&&!withImage{return failure(errors.New("Не удалось привязать активное окно"))}
 current:=func()bool{
  return ctx.Err()==nil&&d.frontmost()==pid&&ctx.Err()==nil&&(!bound||binding.matches(ctx))&&ctx.Err()==nil
 }
 if !current(){return failure(errors.New("Активное окно изменилось или наблюдение отменено"))}
 semantic:=object{"ok":false,"status":"ax_unbound"}
 if bound{
  axCtx,stopAX:=context.WithTimeout(ctx,4*time.Second)
  tree,err:=binding.read(axCtx)
  axExpired:=axCtx.Err()!=nil
  stopAX()
  if errors.Is(err,errSceneWindowChanged){return failure(errSceneWindowChanged)}
  if err!=nil||axExpired{
   semantic=object{"ok":false,"status":"ax_unavailable"}
  }else{
   semantic=uiStructureResult(tree)
   if semantic["ok"]!=true{semantic=object{"ok":false,"status":"ax_unavailable"}}
  }
 }
 if !current(){
  return failure(errors.New("Активное окно изменилось или наблюдение отменено"))
 }
 if !withImage&&semantic["ok"]!=true{return failure(errors.New("Структура окна недоступна"))}
 scene:=object{"status":"scene_observed","semantic":semantic,"image_status":"not_requested","window_bound":bound,
  "note":"Наблюдение не является разрешением на действие. Индексы дерева действуют только в этом наблюдении."}
 if !withImage{
  if bound&&semantic["ok"]==true&&d.publish!=nil&&ctx.Err()==nil{
   if id:=d.publish(pid,binding,semantic);id!=""{
    transferred=true
    scene["scene_id"]=id
    scene["selection_ttl_seconds"]=int(sceneSelectionTTL/time.Second)
   }
  }
  return ok(scene)
 }
 image:=d.capture(ctx)
 id,_:=image["id"].(string)
 if image["ok"]!=true||image["status"]!="preview_ready"||id==""{
  if id!=""{d.discard(id)}
  return failure(errors.New("Локальный снимок не подтверждён"))
 }
 if !current(){
  d.discard(id)
  return failure(errors.New("Активное приложение изменилось или наблюдение отменено; снимок удалён"))
 }
 scene["image_status"]="local_preview_ready"
 scene["preview_id"]=id
 scene["note"]="Дерево и снимок получены последовательно, не атомарно. Снимок только локально; отправка в Gemini требует отдельного подтверждения. Снимок основного дисплея."
 if !bound{scene["note"]="Только визуальный снимок: AX-привязка окна недоступна. Снимок не является основанием для автоматического действия. Отправка в Gemini требует отдельного подтверждения."}
 return ok(scene)
}

func(s *screenStore) discardSceneImage(id string){
 s.mu.Lock()
 defer s.mu.Unlock()
 if id!=""&&s.imageID==id{
  s.imageID=""
  s.image=nil
  s.imageUntil=time.Time{}
 }
}

func(s *screenStore) scene(ctx context.Context,withImage bool)object{
 if !s.operationMu.TryLock(){return failure(errors.New("Другая операция с интерфейсом выполняется"))}
 defer s.operationMu.Unlock()
 if ctx.Err()!=nil{return failure(ctx.Err())}
 s.invalidateControls()
 return observeScreenScene(ctx,withImage,sceneDependencies{
  frontmost:nativeFrontmostPID,
  windowGuard:nativeSceneWindowGuard,
  capture:s.capture,
  discard:s.discardSceneImage,
  publish:s.storeSceneLease,
 })
}

// A post-action read must still refer to the application's PID. A window
// transition within that application is allowed and observed as new state,
// not proof that the requested effect happened.
func(s *screenStore) observeAfterPress(ctx context.Context,pid string)object{
 expected,e:=strconv.ParseInt(pid,10,32)
 if e!=nil||expected<=0{return failure(errors.New("Приложение не определено"))}
 return observeScreenScene(ctx,false,sceneDependencies{
  frontmost:func()int32{
   p:=nativeFrontmostPID()
   if p!=int32(expected){return 0}
   return p
  },
  windowGuard:nativeSceneWindowGuard,
 })
}

// The local approval panel may take foreground focus. For this approved,
// exact-window action only, inspect the target application's own focused
// AX window rather than whatever application is now globally foreground.
// Never capture an image, activate an application, or publish a lease.
func(s *screenStore) observeAfterBoundPress(ctx context.Context,pid string)object{
 expected,e:=strconv.ParseInt(pid,10,32)
 if e!=nil||expected<=0{return failure(errors.New("Приложение не определено"))}
 p:=int32(expected)
 app,bundle:=nativeAppName(p),nativeAppBundleID(p)
 if app==""||bundle==""||protectedScreenApp(app)||protectedScreenApp(bundle){
  return failure(errors.New("Приложение не подтверждено"))
 }
 return observeScreenScene(ctx,false,sceneDependencies{
  frontmost:func()int32{
   if ctx.Err()!=nil||nativeAppName(p)!=app||nativeAppBundleID(p)!=bundle{return 0}
   return p
  },
  windowGuard:nativeSceneWindowGuard,
 })
}
