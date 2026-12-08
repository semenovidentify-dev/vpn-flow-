package main

import (
    "context"
    "errors"
    "time"
)

const uiStructureMaxNodes = 96

type uiNode struct {
    Parent int
    Category int
    Role string
    Actions uint32
    ActionsKnown bool
}

type uiStructure struct {
    Roles [9]int
    Visited int
    Partial bool
    Tree []uiNode
}

var uiRoleNames = [9]string{"buttons", "text_fields", "checkboxes", "menus", "tabs", "lists", "tables", "containers", "other"}

var uiActionNames = [...]string{"press","increment","decrement","show_menu","confirm","cancel","raise"}

func validUIRole(role string) bool {
    if len(role)<3 || len(role)>=64 || role[:2]!="AX" {return false}
    for _, c:=range role[2:] {
        if !(c>='a'&&c<='z'||c>='A'&&c<='Z'||c>='0'&&c<='9'){return false}
    }
    return true
}

// Ordinal IDs are snapshot-local; never usable as action handles.
func validateUITree(s uiStructure)([]object,error) {
    if len(s.Tree)!=s.Visited {return nil,errors.New("Размер дерева не соответствует снимку")}
    counts:=[9]int{}
    tree:=make([]object,0,len(s.Tree))
    for i,n:=range s.Tree {
        if (i==0&&n.Parent!=-1)||(i>0&&(n.Parent<0||n.Parent>=i))||
            n.Category<0||n.Category>=len(counts)||!validUIRole(n.Role)||
            n.Actions>>len(uiActionNames)!=0||(!n.ActionsKnown&&n.Actions!=0) {
            return nil,errors.New("Некорректный элемент дерева интерфейса")
        }
        counts[n.Category]++
        actions:=[]string{}
        for bit,name:=range uiActionNames {if n.Actions&(1<<bit)!=0 {actions=append(actions,name)}}
        tree=append(tree,object{"id":i,"parent":n.Parent,"role":n.Role,"actions":actions,"actions_known":n.ActionsKnown})
    }
    if counts!=s.Roles{return nil,errors.New("Несогласованное дерево интерфейса")}
    return tree,nil
}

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
    tree,err:=validateUITree(s)
    if err!=nil{return failure(err)}
    return ok(object{"status":"ui_structure_read", "nodes":s.Visited, "partial":s.Partial, "roles":roles, "tree":tree})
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
