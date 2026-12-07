//go:build !darwin || !cgo

package main

import "context"

func nativeMinimizeMatchingWindow(context.Context, string) int { return 7 }
