//go:build !darwin || !cgo

package main
import "errors"
func nativeCodeIdentity()object{return failure(errors.New("Security.framework доступен только на macOS"))}
