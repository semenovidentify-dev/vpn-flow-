package main

import (
    "context"
    "errors"
    "time"
    "strings"
    "unicode"
    "unicode/utf8"
)

const uiStructureMaxNodes = 96

type uiNode struct {
    Parent int
    Category int
    Role string
    Actions uint32
    ActionsKnown bool
}

type uiNodeDetails struct {
    Enabled int // unknown, disabled, enabled
    Label string
}

type uiStructure struct {
    Roles [9]int
    Visited int
    Partial bool
    BudgetLimited bool
    Tree []uiNode
    Details []uiNodeDetails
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

// Control titles are untrusted application data. Do not truncate or normalize
// ambiguous labels into a different actionable identity.
func validUIControlLabel(role,label string) bool {
    switch role {
    case "AXButton","AXCheckBox","AXRadioButton","AXMenuButton","AXPopUpButton","AXMenuItem","AXSlider","AXIncrementor","AXScrollBar":
    default:return false
    }
    if label==""||len(label)>384||!utf8.ValidString(label)||utf8.RuneCountInString(label)>128||strings.TrimSpace(label)==""{return false}
    for _,r:=range label {
        if unicode.IsControl(r)||unicode.In(r,unicode.Cf,unicode.Zl,unicode.Zp){return false}
    }
    return true
}

// Candidates are hints, not authorization or executable handles.
// Duplicate visible role/label pairs remain ambiguous, even if disabled.
func uiPressCandidates(tree []object) []int {
    return uiActionCandidates(tree,"press")
}

func uiActionRole(role,action string)bool{
    switch action{
    case "press":
        switch role{case "AXButton","AXCheckBox","AXRadioButton","AXMenuButton","AXPopUpButton":return true}
    case "increment","decrement":
        switch role{case "AXSlider","AXIncrementor","AXScrollBar":return true}
    }
    return false
}

func uiActionCandidates(tree []object,operation string) []int {
    type key struct{role,label string}
    counts:=map[key]int{}
    for _,n:=range tree {
        role,_:=n["role"].(string)
        label,_:=n["label"].(string)
        if validUIControlLabel(role,label){counts[key{role,label}]++}
    }
    out:=[]int{}
    for _,n:=range tree {
        role,_:=n["role"].(string)
        label,_:=n["label"].(string)
        if !uiActionRole(role,operation){continue}
        id,okID:=n["id"].(int)
        actions,okActions:=n["actions"].([]string)
        if !okID||!okActions||n["actions_known"]!=true||n["enabled"]!="enabled"||
            !validUIControlLabel(role,label)||protectedControl(label)||counts[key{role,label}]!=1{continue}
        for _,action:=range actions{if action==operation{out=append(out,id);break}}
    }
    return out
}

// Ordinal IDs are snapshot-local; never usable as action handles.
func validateUITree(s uiStructure)([]object,error) {
    if len(s.Tree)!=s.Visited || (len(s.Details)!=0&&len(s.Details)!=s.Visited) {return nil,errors.New("Размер дерева не соответствует снимку")}
    counts:=[9]int{}
    tree:=make([]object,0,len(s.Tree))
    for i,n:=range s.Tree {
        if (i==0&&(n.Parent!=-1||n.Role!="AXWindow"||n.Category!=7))||(i>0&&(n.Parent<0||n.Parent>=i))||
            n.Category<0||n.Category>=len(counts)||!validUIRole(n.Role)||
            n.Actions>>len(uiActionNames)!=0||(!n.ActionsKnown&&n.Actions!=0) {
            return nil,errors.New("Некорректный элемент дерева интерфейса")
        }
        counts[n.Category]++
        actions:=[]string{}
        for bit,name:=range uiActionNames {if n.Actions&(1<<bit)!=0 {actions=append(actions,name)}}
        entry:=object{"id":i,"parent":n.Parent,"role":n.Role,"actions":actions,"actions_known":n.ActionsKnown,"enabled":"unknown"}
        if len(s.Details)!=0 {
            d:=s.Details[i]
            if d.Enabled<0||d.Enabled>2||((d.Enabled!=0||d.Label!="")&&(!n.ActionsKnown||n.Actions==0)){
                return nil,errors.New("Некорректное состояние элемента")
            }
            if d.Enabled==1{entry["enabled"]="disabled"}else if d.Enabled==2{entry["enabled"]="enabled"}
            if validUIControlLabel(n.Role,d.Label){entry["label"]=d.Label}
        }
        tree=append(tree,entry)
    }
    if counts!=s.Roles{return nil,errors.New("Несогласованное дерево интерфейса")}
    return tree,nil
}

func uiStructureResult(s uiStructure) object {
    if s.Visited < 1 || s.Visited > uiStructureMaxNodes || (s.BudgetLimited&&!s.Partial) {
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
    return ok(object{"status":"ui_structure_read", "nodes":s.Visited, "partial":s.Partial, "budget_limited":s.BudgetLimited, "roles":roles, "tree":tree, "press_candidates":uiPressCandidates(tree), "adjust_candidates":object{"increment":uiActionCandidates(tree,"increment"),"decrement":uiActionCandidates(tree,"decrement")}, "candidate_note":"Индексы — подсказки, не разрешение на действие. Требуется свежая проверка и отдельное подтверждение."})
}

// A stale frontmost application invalidates the snapshot. Only bounded
// control labels are returned; no UI action is executed by this function.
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
