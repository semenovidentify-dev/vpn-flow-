//go:build !darwin

package main
func nativePermissionState()(string,string){return "unknown","unknown"}
func nativePermissionRequest(string)string{return "unknown"}
