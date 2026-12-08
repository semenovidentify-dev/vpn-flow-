//go:build darwin && cgo

package main

/*
#cgo LDFLAGS: -framework AppKit -framework Foundation -framework ApplicationServices
#include "ui_structure.h"
#include <stdlib.h>
*/
import "C"

import (
    "context"
    "errors"
    "runtime/cgo"
    "unsafe"
)

func nativeUIStructure(ctx context.Context,pid int32)(uiStructure,error) {
    return nativeUIStructureBound(ctx,pid,0)
}

func nativeUIStructureBound(ctx context.Context,pid int32,expected C.uintptr_t)(uiStructure,error) {
    return nativeUIStructureRead(ctx,pid,expected,nil)
}

func nativeUIStructureRead(ctx context.Context,pid int32,expected C.uintptr_t,refs *C.HFUIRefs)(uiStructure,error) {
    var out uiStructure
    success:=false
    defer func(){if !success&&refs!=nil{C.homeflow_ui_refs_release(refs)}}()
    if !appKitReady.Load() { return out,errors.New("AppKit не готов") }
    h:=cgo.NewHandle(ctx)
    defer h.Delete()
    var raw C.HFUIStructure
    status:=C.homeflow_ui_structure_bound(C.int(pid),C.uintptr_t(h),expected,&raw,refs)
    switch status {
    case 0:
    case 1:return out,errors.New("Универсальный доступ не подтверждён")
    case 2:return out,errors.New("Доступное активное окно не найдено")
    case 3:return out,errSceneWindowChanged
    case 8:return out,errors.New("Чтение структуры отменено")
    default:return out,errors.New("Структура окна не подтверждена")
    }
    out.Visited=int(raw.visited)
    out.Partial=raw.partial!=0
    for i:=range out.Roles {out.Roles[i]=int(raw.roles[i])}
    if out.Visited<1||out.Visited>uiStructureMaxNodes{return uiStructure{},errors.New("Некорректный размер AX дерева")}
    out.Tree=make([]uiNode,0,out.Visited)
    out.Details=make([]uiNodeDetails,0,out.Visited)
    for i:=0;i<out.Visited;i++{
        n:=raw.nodes[i]
        role:=make([]byte,0,len(n.role))
        for _,c:=range n.role {if c==0{break};role=append(role,byte(c))}
        out.Tree=append(out.Tree,uiNode{Parent:int(n.parent),Category:int(n.category),Role:string(role),Actions:uint32(n.actions),ActionsKnown:n.actions_known!=0})
        label:=make([]byte,0,len(n.label))
        for _,c:=range n.label{if c==0{break};label=append(label,byte(c))}
        out.Details=append(out.Details,uiNodeDetails{Enabled:int(n.enabled),Label:string(label)})
    }
    success=true
    return out,nil
}

func nativeSceneWindowGuard(ctx context.Context,pid int32)(sceneWindowBinding,error) {
    if ctx.Err()!=nil||!appKitReady.Load(){return sceneWindowBinding{},errors.New("Активное окно недоступно")}
    held:=C.homeflow_ui_window_hold(C.int(pid))
    if held==0{return sceneWindowBinding{},errors.New("Не удалось привязать активное окно")}
    var original,latest C.HFUIRefs
    haveOriginal,haveLatest:=false,false
    release:=func(){
        C.homeflow_ui_refs_release(&original)
        C.homeflow_ui_refs_release(&latest)
        C.homeflow_ui_window_release(held)
    }
    if ctx.Err()!=nil{release();return sceneWindowBinding{},ctx.Err()}
    matches:=func(c context.Context)bool{
        return c.Err()==nil&&appKitReady.Load()&&C.homeflow_ui_window_matches(C.int(pid),held)==1&&c.Err()==nil
    }
    read:=func(c context.Context)(uiStructure,error){
        if c.Err()!=nil{return uiStructure{},c.Err()}
        if !haveOriginal{
            snapshot,err:=nativeUIStructureRead(c,pid,held,&original)
            haveOriginal=err==nil
            return snapshot,err
        }
        C.homeflow_ui_refs_release(&latest)
        haveLatest=false
        snapshot,err:=nativeUIStructureRead(c,pid,held,&latest)
        haveLatest=err==nil
        return snapshot,err
    }
    sameTarget:=func(c context.Context,index int)bool{
        return c.Err()==nil&&haveOriginal&&haveLatest&&index>=0&&index<uiStructureMaxNodes&&
            C.homeflow_ui_refs_same(&original,&latest,C.int(index))==1&&c.Err()==nil
    }
    describe:=func(c context.Context)(sceneActionIdentity,error){
        if c.Err()!=nil{return sceneActionIdentity{},c.Err()}
        var title [C.HF_UI_LABEL_BYTES]C.char
        if C.homeflow_ui_window_title(C.int(pid),held,&title[0],C.int(len(title)))!=1{return sceneActionIdentity{},errors.New("Название исходного окна недоступно")}
        result:=sceneActionIdentity{app:nativeAppName(pid),bundle:nativeAppBundleID(pid),window:C.GoString(&title[0])}
        if c.Err()!=nil||!validSceneActionIdentity(result){return sceneActionIdentity{},errors.New("Приложение или окно недоступно для действия")}
        return result,nil
    }
    press:=func(c context.Context,target sceneTarget,identity sceneActionIdentity)(string,error){
        if !sameTarget(c,target.id)||!validSceneActionIdentity(identity)||protectedControl(target.label){return "",errors.New("Элемент изменился")}
        actual,err:=describe(c)
        if err!=nil||actual!=identity||c.Err()!=nil{return "",errors.New("Исходное приложение или окно изменилось")}
        role,label,title:=C.CString(target.role),C.CString(target.label),C.CString(identity.window)
        defer C.free(unsafe.Pointer(role));defer C.free(unsafe.Pointer(label));defer C.free(unsafe.Pointer(title))
        h:=cgo.NewHandle(c);defer h.Delete()
        status:=C.homeflow_ui_refs_press(C.int(pid),C.uintptr_t(h),held,&original,&latest,C.int(target.id),role,label,title)
        switch status{
        case 0:return "press_accepted",nil
        case 9:return "",errors.New("Нажатие могло выполниться; результат неизвестен. Не повторяю.")
        default:return "",errors.New("Исходное окно или элемент больше не подтверждены")
        }
    }
    return sceneWindowBinding{matches:matches,read:read,release:release,sameTarget:sameTarget,describe:describe,press:press},nil
}
