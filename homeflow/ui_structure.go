package main

import (
    "context"
    "errors"
    "time"
)

const uiStructureMaxNodes = 96

type uiStructure struct {
    Roles [9]int
    Visited int
    Partial bool
}

var uiRoleNames = [9]string{"buttons", "text_fields", "checkboxes", "menus", "tabs", "lists", "tables", "containers", "other"}

func uiStructureResult(s uiStructure) object {
    if s.Visited < 1 || s.Visited > uiStructureMaxNodes {
        return failure(errors.New("Некорректная структура окна"))
    }
    total := 0
    roles := object{}
    for i, count := range s.Roles {
        if count < 0 || count > s.Visited {
            return failure(errors.New("Некорректный счётчик элементов"))
        }
        total += count
        roles[uiRoleNames[i]] = count
    }
    if total != s.Visited {
        return failure(errors.New("Неполная проверка счётчиков элементов"))
    }
    return ok(object{"status":"ui_structure_read", "nodes":s.Visited, "partial":s.Partial, "roles":roles})
}

// A stale frontmost application invalidates the snapshot. No application
// content is returned, and no UI action is executed by this function.
func readUIStructure(ctx context.Context, frontmost func() int32, read func(context.Context,int32)(uiStructure,error)) object {
    ctx, cancel := context.WithTimeout(ctx, 4*time.Second)
    defer cancel()
    if err := ctx.Err(); err != nil { return failure(err) }
    pid := frontmost()
    if pid <= 0 { return failure(errors.New("Активное приложение не определено")) }
    if err := ctx.Err(); err != nil { return failure(err) }
    s, err := read(ctx,pid)
    if err != nil { return failure(err) }
    if err := ctx.Err(); err != nil { return failure(err) }
    if frontmost()!=pid { return failure(errors.New("Активное приложение изменилось")) }
    if err := ctx.Err(); err != nil { return failure(err) }
    return uiStructureResult(s)
}

func activeUIStructure(ctx context.Context) object {
    return readUIStructure(ctx, nativeFrontmostPID, nativeUIStructure)
}
