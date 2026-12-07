//go:build !darwin || !cgo

package main

func nativeMinimizeMatchingWindow(string) int { return 7 }
