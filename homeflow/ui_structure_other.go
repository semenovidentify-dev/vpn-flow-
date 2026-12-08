//go:build !darwin || !cgo

package main

import (
    "context"
    "errors"
)

func nativeUIStructure(context.Context,int32)(uiStructure,error) {
    return uiStructure{},errors.New("Чтение структуры доступно только на macOS")
}
