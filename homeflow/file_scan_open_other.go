//go:build !darwin && !linux

package main

import "os"

func openScanFile(path string)(*os.File,error){return nil,os.ErrInvalid}
