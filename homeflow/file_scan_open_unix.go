//go:build darwin || linux

package main

import (
 "os"
 "syscall"
)

// Reject a replaced leaf symlink and avoid blocking on a substituted FIFO.
// Parent-directory changes remain possible; scanHash checks inode/size/time
// on the opened descriptor and validates the path before and after reading.
func openScanFile(path string)(*os.File,error){
 fd,e:=syscall.Open(path,syscall.O_RDONLY|syscall.O_NOFOLLOW|syscall.O_NONBLOCK|syscall.O_CLOEXEC,0)
 if e!=nil{return nil,e}
 f:=os.NewFile(uintptr(fd),path)
 if f==nil{_ = syscall.Close(fd);return nil,os.ErrInvalid}
 st,e:=f.Stat()
 if e!=nil{_ = f.Close();return nil,e}
 if !st.Mode().IsRegular(){_ = f.Close();return nil,os.ErrInvalid}
 return f,nil
}
