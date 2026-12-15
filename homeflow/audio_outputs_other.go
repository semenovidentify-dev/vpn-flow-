//go:build !darwin || !cgo

package main

import "errors"

func nativeAudioOutputs() object {
	return failure(errors.New("Core Audio недоступен"))
}
