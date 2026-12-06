//go:build darwin && cgo

package main

import (
 "testing"
 "time"
)

func TestNativeForegroundWithoutRunLoop(t *testing.T) {
 result := make(chan int32, 1)
 go func(){ result <- nativeFrontmostPID() }()
 select {
 case pid := <-result:
  if pid != 0 { t.Fatalf("uninitialized AppKit returned PID %d", pid) }
 case <-time.After(2*time.Second):
  t.Fatal("native foreground query hung without an AppKit run loop")
 }
}
