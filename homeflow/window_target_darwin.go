//go:build darwin && cgo

package main

/*
#cgo LDFLAGS: -framework AppKit -framework Foundation -framework ApplicationServices
#include <stdlib.h>
int homeflow_minimize_matching_window(const char *names);
*/
import "C"

import "unsafe"

func nativeMinimizeMatchingWindow(names string) int {
	if !appKitReady.Load() {
		return 7
	}
	p := C.CString(names)
	defer C.free(unsafe.Pointer(p))
	return int(C.homeflow_minimize_matching_window(p))
}
