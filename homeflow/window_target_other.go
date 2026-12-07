//go:build !darwin || !cgo

package main

import "context"

func nativeSetMatchingWindow(context.Context, string, int) int { return 7 }
