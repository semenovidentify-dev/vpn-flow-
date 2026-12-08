//go:build darwin && cgo

package main

/*
#cgo LDFLAGS: -framework AppKit -framework Foundation -framework ApplicationServices
#include "ui_structure.h"
*/
import "C"

import (
    "context"
    "errors"
    "runtime/cgo"
)

func nativeUIStructure(ctx context.Context,pid int32)(uiStructure,error) {
    return nativeUIStructureBound(ctx,pid,0)
}

func nativeUIStructureBound(ctx context.Context,pid int32,expected C.uintptr_t)(uiStructure,error) {
    var out uiStructure
    if !appKitReady.Load() { return out,errors.New("AppKit не готов") }
    h:=cgo.NewHandle(ctx)
    defer h.Delete()
    var raw C.HFUIStructure
    status:=C.homeflow_ui_structure_bound(C.int(pid),C.uintptr_t(h),expected,&raw)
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
    return out,nil
}

func nativeSceneWindowGuard(ctx context.Context,pid int32)(sceneWindowBinding,error) {
    if ctx.Err()!=nil||!appKitReady.Load(){return sceneWindowBinding{},errors.New("Активное окно недоступно")}
    held:=C.homeflow_ui_window_hold(C.int(pid))
    if held==0{return sceneWindowBinding{},errors.New("Не удалось привязать активное окно")}
    release:=func(){C.homeflow_ui_window_release(held)}
    if ctx.Err()!=nil{release();return sceneWindowBinding{},ctx.Err()}
    matches:=func(c context.Context)bool{
        return c.Err()==nil&&appKitReady.Load()&&C.homeflow_ui_window_matches(C.int(pid),held)==1&&c.Err()==nil
    }
    read:=func(c context.Context)(uiStructure,error){
        if c.Err()!=nil{return uiStructure{},c.Err()}
        return nativeUIStructureBound(c,pid,held)
    }
    return sceneWindowBinding{matches:matches,read:read,release:release},nil
}
