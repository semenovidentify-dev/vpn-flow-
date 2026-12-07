//go:build darwin || linux

package main

import (
 "os"
 "path/filepath"
 "syscall"
 "testing"
)

func TestModule06ScanOpenRejectsSymlinkFIFO(t *testing.T){
 root:=t.TempDir();regular:=filepath.Join(root,"regular")
 if e:=os.WriteFile(regular,[]byte("test"),0600);e!=nil{t.Fatal(e)}
 f,e:=openScanFile(regular);if e!=nil{t.Fatal(e)};_ = f.Close()
 link:=filepath.Join(root,"link");if e:=os.Symlink(regular,link);e!=nil{t.Fatal(e)}
 fifo:=filepath.Join(root,"fifo");if e:=syscall.Mkfifo(fifo,0600);e!=nil{t.Fatal(e)}
 for _,p:=range []string{link,fifo,root}{f,e:=openScanFile(p);if e==nil{_ = f.Close();t.Fatal("nonregular accepted",p)}}
}
