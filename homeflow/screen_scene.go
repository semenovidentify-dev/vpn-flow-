package main

import (
 "context"
 "errors"
 "time"
)

// A scene is a short-lived observation, not an authorization to act.
// AX IDs belong only to the tree. Screenshot IDs belong to the existing
// local preview/explicit-consent flow. Never embed screenshot bytes here.
type sceneDependencies struct {
 frontmost func() int32
 windowGuard func(context.Context,int32)(func(context.Context)bool,func(),error)
 structure func(context.Context,int32)(uiStructure,error)
 capture func(context.Context)object
 discard func(string)
}

func observeScreenScene(ctx context.Context, withImage bool, d sceneDependencies) object {
 ctx,cancel:=context.WithTimeout(ctx,10*time.Second)
 defer cancel()
 if err:=ctx.Err();err!=nil{return failure(err)}
 pid:=d.frontmost()
 if pid<=0{return failure(errors.New("Активное приложение не определено"))}
 if err:=ctx.Err();err!=nil{return failure(err)}
 matches,release,guardErr:=d.windowGuard(ctx,pid)
 bound:=guardErr==nil&&matches!=nil&&release!=nil
 if release!=nil{defer release()}
 if !bound&&!withImage{return failure(errors.New("Не удалось привязать активное окно"))}
 current:=func()bool{
  return ctx.Err()==nil&&d.frontmost()==pid&&ctx.Err()==nil&&(!bound||matches(ctx))&&ctx.Err()==nil
 }
 if !current(){return failure(errors.New("Активное окно изменилось или наблюдение отменено"))}
 semantic:=object{"ok":false,"status":"ax_unbound"}
 if bound{
  axCtx,stopAX:=context.WithTimeout(ctx,4*time.Second)
  tree,err:=d.structure(axCtx,pid)
  axExpired:=axCtx.Err()!=nil
  stopAX()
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
 if !withImage{return ok(scene)}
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
 return observeScreenScene(ctx,withImage,sceneDependencies{
  frontmost:nativeFrontmostPID,
  windowGuard:nativeSceneWindowGuard,
  structure:nativeUIStructure,
  capture:s.capture,
  discard:s.discardSceneImage,
 })
}
