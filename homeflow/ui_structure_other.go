//go:build !darwin || !cgo

package main

import (
    "context"
    "errors"
)

func nativeUIStructure(context.Context,int32)(uiStructure,error) {
    return uiStructure{},errors.New("Чтение структуры доступно только на macOS")
}

func nativeSceneWindowGuard(context.Context,int32)(func(context.Context)bool,func(),error) {
    return nil,nil,errors.New("Привязка окна доступна только на macOS")
}
