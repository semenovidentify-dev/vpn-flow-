package main

import (
 "errors"
 "fmt"
 "os"
 "os/exec"
 "path/filepath"
 "runtime"
 "strconv"
 "syscall"
 "time"
)

// The same signed executable serves as a short-lived, detached supervisor.
// It never grants permissions, runs a shell, or signals another process.
// LaunchServices starts the new app only after the old PID is gone.
func scheduleAppRestart()error{
 if runtime.GOOS!="darwin"{return errors.New("Требуется macOS")}
 if _,e:=runningBundlePath();e!=nil{return e}
 exe,e:=os.Executable();if e!=nil{return e}
 cmd:=exec.Command(exe,"--restart-supervisor",strconv.Itoa(os.Getpid()))
 if e=cmd.Start();e!=nil{return fmt.Errorf("Не удалось запланировать перезапуск: %w",e)}
 go cmd.Wait()
 return nil
}
func restartedWithoutBrowser(args []string)bool{
 return len(args)==2&&args[1]=="--homeflow-restart"
}
func runRestartSupervisor(args []string)(bool,error){
 if len(args)<2||args[1]!="--restart-supervisor"{return false,nil}
 if len(args)!=3{return true,errors.New("Некорректный перезапуск")}
 pid,e:=strconv.Atoi(args[2]);if e!=nil||pid<=1||pid==os.Getpid(){return true,errors.New("Некорректный PID")}
 exe,e:=os.Executable();if e!=nil{return true,e}
 path:=filepath.Clean(filepath.Join(filepath.Dir(exe),"../.."))
 if filepath.Ext(path)!=".app"{return true,errors.New("Не найден пакет Home Flow")}
 deadline:=time.Now().Add(12*time.Second)
 for {
  e=syscall.Kill(pid,0)
  if errors.Is(e,syscall.ESRCH){break}
  if e!=nil&&!errors.Is(e,syscall.EPERM){return true,e}
  if time.Now().After(deadline){return true,errors.New("Предыдущий Home Flow не завершился")}
  time.Sleep(100*time.Millisecond)
 }
 return true,exec.Command("/usr/bin/open","-n",path,"--args","--homeflow-restart").Run()
}
