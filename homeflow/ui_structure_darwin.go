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
    var out uiStructure
    if !appKitReady.Load() { return out,errors.New("AppKit не готов") }
    h:=cgo.NewHandle(ctx)
    defer h.Delete()
    var raw C.HFUIStructure
    status:=C.homeflow_ui_structure(C.int(pid),C.uintptr_t(h),&raw)
    switch status {
    case 0:
    case 1:return out,errors.New("Универсальный доступ не подтверждён")
    case 2:return out,errors.New("Доступное активное окно не найдено")
    case 8:return out,errors.New("Чтение структуры отменено")
    default:return out,errors.New("Структура окна не подтверждена")
    }
    out.Visited=int(raw.visited)
    out.Partial=raw.partial!=0
    for i:=range out.Roles {out.Roles[i]=int(raw.roles[i])}
    return out,nil
}
