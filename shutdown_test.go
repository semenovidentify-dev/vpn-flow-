package main

import (
 "io"
 "net"
 "net/http"
 "strings"
 "testing"
 "time"
)

func TestGracefulStopWaitsForActiveRequest(t *testing.T) {
 ln, err := net.Listen("tcp","127.0.0.1:0")
 if err != nil { t.Fatal(err) }
 defer ln.Close()
 a := &App{dir:t.TempDir(),key:"secret",host:ln.Addr().String(),stopDone:make(chan struct{})}
 entered, release := make(chan struct{}),make(chan struct{})
 released := false
 defer func(){if !released {close(release)}}()
 a.server=&http.Server{Handler:http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  if r.URL.Path=="/hold" {close(entered);<-release;io.WriteString(w,"finished");return}
  a.ServeHTTP(w,r)
 })}
 defer a.server.Close()
 served:=make(chan error,1)
 go func(){served<-a.server.Serve(ln)}()
 c:=&http.Client{Timeout:4*time.Second}
 defer c.CloseIdleConnections()
 base:="http://"+a.host
 held:=make(chan string,1)
 go func(){r,e:=c.Get(base+"/hold");if e!=nil{held<-e.Error();return};defer r.Body.Close();b,e:=io.ReadAll(r.Body);if e!=nil{held<-e.Error();return};held<-string(b)}()
 select{case <-entered:case <-time.After(3*time.Second):t.Fatal("active request never started")}
 req,e:=http.NewRequest("POST",base+"/api/stop",strings.NewReader("{}"));if e!=nil{t.Fatal(e)}
 req.Header.Set("X-Flow-Key","secret")
 r,e:=c.Do(req);if e!=nil{t.Fatal(e)}
 b,e:=io.ReadAll(r.Body);r.Body.Close();if e!=nil||r.StatusCode!=200||!strings.Contains(string(b),"ok"){t.Fatal(string(b),e)}
 select{case <-a.stopDone:t.Fatal("shutdown ended before active request");default:}
 close(release);released=true
 select{case got:=<-held:if got!="finished"{t.Fatal(got)};case <-time.After(4*time.Second):t.Fatal("active request lost")}
 select{case <-a.stopDone:case <-time.After(4*time.Second):t.Fatal("shutdown did not complete")}
 select{case e:=<-served:if e!=http.ErrServerClosed{t.Fatal(e)};case <-time.After(4*time.Second):t.Fatal("server did not exit")}
}
