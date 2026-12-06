//go:build darwin

package main
import (
 "os"
 "syscall"
 "time"
)
func downloadFileDate(info os.FileInfo)time.Time{
 if st,ok:=info.Sys().(*syscall.Stat_t);ok&&st.Birthtimespec.Sec>0{return time.Unix(st.Birthtimespec.Sec,st.Birthtimespec.Nsec)}
 return info.ModTime()
}
