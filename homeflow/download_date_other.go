//go:build !darwin

package main
import ("os";"time")
func downloadFileDate(info os.FileInfo)time.Time{return info.ModTime()}
