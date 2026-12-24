//go:build olcrtc_interop

// A synthetic loopback KTalk front + actual olcrtc CLI. No production service,
// account, URL, or credentials are used.
package ktalkfake

import (
    "bytes"
    "context"
    "crypto/sha256"
    "encoding/hex"
    "encoding/json"
    "fmt"
    "io"
    "net"
    "net/http"
    "os"
    "os/exec"
    "path/filepath"
    "sort"
    "strconv"
    "strings"
    "sync"
    "syscall"
    "testing"
    "time"
)

func managerLocalAddr(t *testing.T) string {
    t.Helper()
    l, err := net.Listen("tcp", "127.0.0.1:0")
    if err != nil { t.Fatal(err) }
    addr := l.Addr().String()
    if err = l.Close(); err != nil { t.Fatal(err) }
    return addr
}

type managerChild struct {
    cmd *exec.Cmd
    done chan struct{}
    cancel context.CancelFunc
    stopOnce sync.Once
    logPath string
}

func (c *managerChild) stop() {
    c.stopOnce.Do(func(){
        c.cancel()
        select {
        case <-c.done:
        case <-time.After(15*time.Second):
            _ = syscall.Kill(-c.cmd.Process.Pid, syscall.SIGKILL)
            <-c.done
        }
    })
}

func startManagerChild(t *testing.T, f *Front, name, cfg string) *managerChild {
    t.Helper()
    dir := t.TempDir()
    conf := filepath.Join(dir, "conf.yaml")
    logPath := filepath.Join(dir, "child.log")
    if err:=os.WriteFile(conf, []byte(cfg),0600); err != nil { t.Fatal(err) }
    out, err := os.OpenFile(logPath,os.O_CREATE|os.O_WRONLY|os.O_TRUNC,0600)
    if err != nil { t.Fatal(err) }
    ctx,cancel:=context.WithTimeout(context.Background(),rustLifetime)
    cmd:=exec.CommandContext(ctx,serverBinary(t),conf)
    cmd.Stdout,cmd.Stderr=out,out
    cmd.SysProcAttr=rustChildProc()
    cmd.Cancel=func()error{return syscall.Kill(-cmd.Process.Pid,syscall.SIGTERM)}
    cmd.WaitDelay=10*time.Second
    for _,kv:=range os.Environ(){
        if !strings.HasPrefix(kv,"OLCRTC_TEST_") && !strings.HasPrefix(kv,"OLCRTC_KTALKFAKE_"){cmd.Env=append(cmd.Env,kv)}
    }
    cmd.Env=append(cmd.Env,
        "OLCRTC_TEST_BRIDGE_DELAY=0s","OLCRTC_TEST_ALLOW_PRIVATE_TARGETS=1",
        "OLCRTC_KTALKFAKE_API="+f.Base(),"OLCRTC_KTALKFAKE_TLS="+f.TLSBase())
    err=cmd.Start()
    _=out.Close()
    if err!=nil{cancel();t.Fatal(err)}
    child:=&managerChild{cmd:cmd,done:make(chan struct{}),cancel:cancel,logPath:logPath}
    go func(){ _=cmd.Wait();close(child.done) }()
    t.Cleanup(func(){
        child.stop()
        if t.Failed(){raw,_:=os.ReadFile(child.logPath); t.Logf("%s CLI: %s",name,rustTail(quietSCTP(string(raw)),40))}
    })
    return child
}

type managerStatsReply struct {
   Link string `json:"link"`
   Sessions *map[string]int `json:"sessions"`
   RingKeyIDs *[]string `json:"ring_key_ids"`
   Total struct { Up, Down uint64 } `json:"total"`
}

func TestManagerKtalkStatsLifecycle(t *testing.T) {
    f:=startFront(t)
    statsAddr,socksAddr:=managerLocalAddr(t),managerLocalAddr(t)
    if statsAddr==socksAddr { socksAddr=managerLocalAddr(t) }
    key2:=strings.Repeat("34",32)
    keyID:=func(key string)string{raw,err:=hex.DecodeString(key);if err!=nil{t.Fatal(err)};sum:=sha256.Sum256(raw);return hex.EncodeToString(sum[:])[:16]}
    kid1,kid2:=keyID(rustKey),keyID(key2)
    want:=[]string{kid1,kid2};sort.Strings(want)
    common:="auth: { provider: ktalkfake }\nroom: { id: "+strconv.Quote(Link)+" }\nnet: { transport: datachannel, dns: \"127.0.0.1:53\" }\n"
    f.Hub().FixJID(serverUser)
    srv:=startManagerChild(t,f,"server","mode: srv\n"+common+"crypto: { keys: ["+strconv.Quote(rustKey)+", "+strconv.Quote(key2)+"] }\nstats: { listen: "+strconv.Quote(statsAddr)+" }\n")
    httpClient:=&http.Client{Timeout:time.Second,Transport:&http.Transport{Proxy:nil}}
    t.Cleanup(httpClient.CloseIdleConnections)
    read:=func()(managerStatsReply,bool){
        var s managerStatsReply
        resp,err:=httpClient.Get("http://"+statsAddr+"/stats")
        if err!=nil{return s,false}
        defer resp.Body.Close()
        raw,err:=io.ReadAll(io.LimitReader(resp.Body,65537))
        if err!=nil || resp.StatusCode!=200 || len(raw)>65536{return s,false}
        if bytes.Contains(raw,[]byte(rustKey))||bytes.Contains(raw,[]byte(key2))||bytes.Contains(raw,[]byte(Link)){t.Fatal("secret in stats")}
        if json.Unmarshal(raw,&s)!=nil{return s,false}
        return s,true
    }
    ringOK:=func(s managerStatsReply)bool{return s.RingKeyIDs!=nil && strings.Join(*s.RingKeyIDs,",")==strings.Join(want,",")}
    within(t,90*time.Second,"loopback stats reports joined, empty sessions and complete ring",func()bool{
        select{case <-srv.done:t.Fatal("server stopped before joining");default:}
        s,ok:=read()
        return ok&&s.Link=="up"&&ringOK(s)&&s.Sessions!=nil&&len(*s.Sessions)==0
    })
    _,port,err:=net.SplitHostPort(socksAddr)
    if err!=nil{t.Fatal(err)}
    f.Hub().FixJID(clientUser)
    cli:=startManagerChild(t,f,"client","mode: cli\n"+common+"crypto: { key: "+strconv.Quote(rustKey)+" }\nsocks: { host: 127.0.0.1, port: "+port+" }\n")
    within(t,90*time.Second,"per-key live session on KTalk front",func()bool{
        select{case <-cli.done:t.Fatal("client stopped before joining");default:}
        s,ok:=read()
        return ok&&s.Link=="up"&&ringOK(s)&&s.Sessions!=nil&&len(*s.Sessions)==1&&(*s.Sessions)[kid1]==1
    })
    startOrigin(t).pullSoon(t,socksAddr,60*time.Second)
    within(t,10*time.Second,"traffic attributed after real SOCKS tunnel",func()bool{
        s,ok:=read()
        return ok&&s.Total.Down>=blobSize&&ringOK(s)&&s.Sessions!=nil&&(*s.Sessions)[kid1]==1
    })
    cli.stop()
    within(t,30*time.Second,"disconnected session disappears without clearing counters",func()bool{
        s,ok:=read()
        return ok&&s.Link=="up"&&ringOK(s)&&s.Sessions!=nil&&len(*s.Sessions)==0&&s.Total.Down>=blobSize
    })
    t.Log(fmt.Sprintf("KTalk stats lifecycle: joined empty, authenticated peer, %d bytes SOCKS, peer left, ring unchanged",blobSize))
}
