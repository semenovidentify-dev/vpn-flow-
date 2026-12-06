//go:build darwin && !cgo

package main

// Production is compiled with the Apple SDK on macOS, CGO_ENABLED=1.
// A cross-compiled binary must never pretend that permissions were verified.
func nativePermissionState()(string,string){return "unknown","unknown"}
