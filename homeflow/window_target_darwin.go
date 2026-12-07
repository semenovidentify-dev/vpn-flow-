//go:build darwin && cgo

package main

/*
#cgo LDFLAGS: -framework AppKit -framework Foundation -framework ApplicationServices
#include <stdlib.h>
#include <stdint.h>
int homeflow_set_matching_window(const char *names, int operation, uintptr_t handle);
*/
import "C"

import (
	"context"
	"runtime/cgo"
	"unsafe"
)

//export HomeFlowWindowCancelled
func HomeFlowWindowCancelled(handle C.uintptr_t) C.int {
	if cgo.Handle(handle).Value().(context.Context).Err() != nil {
		return 1
	}
	return 0
}

func nativeSetMatchingWindow(ctx context.Context, names string, operation int) int {
	if !appKitReady.Load() {
		return 7
	}
	p := C.CString(names)
	defer C.free(unsafe.Pointer(p))
	// The native call is synchronous; it never stores the handle.
	h := cgo.NewHandle(ctx)
	defer h.Delete()
	return int(C.homeflow_set_matching_window(p, C.int(operation), C.uintptr_t(h)))
}
