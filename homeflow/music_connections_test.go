package main

import (
 "context"
 "encoding/json"
 "errors"
 "net"
 "net/http"
 "net/http/httptest"
 "os"
 "strings"
 "testing"
 "testing/fstest"

 "homeflow/internal/musicflow"
)

const testPairing="11111111111111111111111111111111"
const testAdapter="222222222222222222222222222222222222222222222222"
func connectionFixture(t *testing.T)*musicConnections{
 t.Helper()
 service:=musicflow.NewService(testPairing,testAdapter,fstest.MapFS{"remote.html":{Data:[]byte("fixture")}})
 m:=newMusicConnections(service,testPairing,testAdapter,t.TempDir())
 m.addresses=func()[]musicLANAddress{return []musicLANAddress{{IP:"192.168.10.2",Interface:"test",network:&net.IPNet{IP:net.IPv4(192,168,10,2).To4(),Mask:net.CIDRMask(24,32)}},{IP:"192.168.11.2",Interface:"test2",network:&net.IPNet{IP:net.IPv4(192,168,11,2).To4(),Mask:net.CIDRMask(24,32)}}}}
 m.listen=func(network,address string)(net.Listener,error){
  if address!="192.168.10.2:8766"&&address!="192.168.11.2:8766"{t.Fatalf("invalid bind %s",address)}
  return net.Listen("tcp4","127.0.0.1:0")
 }
 t.Cleanup(m.close)
 return m
}
func TestMusicConnectionsStatusAndReveal(t *testing.T){
 m:=connectionFixture(t);ctx:=context.Background()
 s:=m.command(ctx,"status","")
 if s["ok"]!=true||s["player_online"]!=false||s["lan_enabled"]!=false{t.Fatalf("bad initial state: %#v",s)}
 raw,_:=json.Marshal(s);if strings.Contains(string(raw),testPairing)||strings.Contains(string(raw),testAdapter){t.Fatal("secret in status")}
 r:=m.command(ctx,"reveal","");if r["pairing_code"]!=testPairing||r["local_url"]!="http://127.0.0.1:8766/music#"+testPairing||r["android_url"]!=""{t.Fatal("bad loopback pairing")}
 if _,ok:=r["adapter_key"];ok{t.Fatal("adapter revealed without explicit request")}
 if m.command(ctx,"adapter","")["adapter_key"]!=testAdapter{t.Fatal("bad adapter")}
}
func TestMusicConnectionsEnableSwitchDisable(t *testing.T){
 m:=connectionFixture(t);ctx:=context.Background()
 for _,bad:=range []string{"0.0.0.0","127.0.0.1","8.8.8.8","192.168.12.2","192.168.10.2:8766"}{if m.command(ctx,"enable",bad)["ok"]==true{t.Fatalf("accepted %q",bad)}}
 if r:=m.command(ctx,"enable","192.168.10.2");r["lan_enabled"]!=true||r["lan_ip"]!="192.168.10.2"{t.Fatalf("enable failed: %#v",r)}
 if b,e:=os.ReadFile(m.path);e!=nil||string(b)!="192.168.10.2\n"{t.Fatal("not persisted")}
 if r:=m.command(ctx,"reveal","");r["android_url"]!="http://192.168.10.2:8766/#"+testPairing{t.Fatal("bad LAN link")}
 old:=m.server
 if r:=m.command(ctx,"enable","192.168.10.2");r["ok"]!=true||m.server!=old{t.Fatal("same address restarted listener")}
 m.listen=func(string,string)(net.Listener,error){return nil,errors.New("bind failed")}
 if r:=m.command(ctx,"enable","192.168.11.2");r["ok"]==true||m.server!=old||m.ip!="192.168.10.2"{t.Fatal("failed switch damaged old listener")}
 if r:=m.command(ctx,"disable","");r["lan_enabled"]!=false||m.server!=nil{t.Fatal("disable failed")}
 if _,e:=os.Stat(m.path);!os.IsNotExist(e){t.Fatal("disable not persisted")}
 if m.command(ctx,"reveal","")["android_url"]!=""{t.Fatal("stale URL")}
}
func TestMusicConnectionsStartupAndFailedPersist(t *testing.T){
 m:=connectionFixture(t)
 if err:=os.WriteFile(m.path,[]byte("192.168.10.2\n"),0600);err!=nil{t.Fatal(err)}
 m.start()
 if m.ip!="192.168.10.2"||m.server==nil{t.Fatal("saved setting not restored")}
 old:=m.server
 if err:=os.Remove(m.path);err!=nil{t.Fatal(err)}
 if err:=os.Symlink("missing",m.path);err!=nil{t.Fatal(err)}
 r:=m.command(context.Background(),"enable","192.168.11.2")
 if r["ok"]==true||m.server!=old||m.ip!="192.168.10.2"{t.Fatal("failed persist changed live listener")}
 if r=m.command(context.Background(),"disable","");r["ok"]==true||m.server!=old{t.Fatal("unsafe disable")}
}
func TestMusicConnectionsEndpointLocalOnly(t *testing.T){
 m:=connectionFixture(t)
 c:=&homeCore{music:m.service,connections:m,stateDir:t.TempDir()}
 const host="127.0.0.1:8766";const token="fixture-local-token"
 h:=handlerWithCore(c,host,token,"",nil,func(){},nil)
 call:=func(peer,origin,secret,method,body string)*httptest.ResponseRecorder{
  r:=httptest.NewRequest(method,"/music_connections",strings.NewReader(body));r.Host=host;r.RemoteAddr=peer
  r.Header.Set("Origin",origin);r.Header.Set("X-Home-Flow",secret);r.Header.Set("Content-Type","application/json")
  w:=httptest.NewRecorder();h.ServeHTTP(w,r);return w
 }
 for _,args:=range [][]string{{"192.168.10.3:1234","http://"+host,token,"POST"},{"127.0.0.1:1234","http://example.test",token,"POST"},{"127.0.0.1:1234","http://"+host,"wrong","POST"},{"127.0.0.1:1234","http://"+host,token,"GET"}}{
  w:=call(args[0],args[1],args[2],args[3],`{"action":"reveal"}`);if w.Code!=403||strings.Contains(w.Body.String(),testPairing){t.Fatal("unauthorized secret response")}
 }
 w:=call("127.0.0.1:1234","http://"+host,token,"POST",`{"action":"reveal"}`);if w.Code!=200||!strings.Contains(w.Body.String(),testPairing){t.Fatal("authorized reveal failed")}
 w=call("127.0.0.1:1234","http://"+host,token,"POST",`{"action":"reveal"} {}`);if w.Code!=400{t.Fatal("trailing JSON accepted")}
 // The LAN listener serves only music routes; never proxy the local secret endpoint.
 lan:=m.service.Handler("192.168.10.2:8766",&net.IPNet{IP:net.IPv4(192,168,10,2),Mask:net.CIDRMask(24,32)})
 r:=httptest.NewRequest(http.MethodPost,"/music_connections",strings.NewReader(`{"action":"reveal"}`));r.Host="192.168.10.2:8766";r.RemoteAddr="192.168.10.3:1234";r.Header.Set("Authorization","Bearer "+testPairing)
 w=httptest.NewRecorder();lan.ServeHTTP(w,r);if w.Code!=404||strings.Contains(w.Body.String(),testAdapter){t.Fatal("LAN exposed pairing administration")}
}

func TestHomeNetworkChange(t *testing.T){
 for _,name:=range []string{"utun5","tun0","lo0","bridge0","awdl0"}{if physicalEthernet.MatchString(name){t.Fatal(name)}}
 if !physicalEthernet.MatchString("en0"){t.Fatal("missing interface")}
 m:=connectionFixture(t)
 if m.command(context.Background(),"enable","192.168.10.2")["ok"]!=true{t.Fatal("initial bind")}
 m.addresses=func()[]musicLANAddress{return nil}
 if m.command(context.Background(),"reveal","")["android_url"]!=""{t.Fatal("stale address")}
}

func TestMusicPlayerActions(t *testing.T) {
	s:=musicflow.New(false)
	for _,tc:=range [][2]string{{"play","null"},{"pause","null"},{"previous","null"},{"next","null"},{"volume","35"},{"seek","60"},{"refresh_queue","null"},{"show_lyrics","null"},{"select_track",`"125"`}}{
		state:=musicflow.State{"connected":json.RawMessage("true")}
		_,_ = s.Poll(state)
		id,e:=s.Submit(tc[0],json.RawMessage(tc[1]));if e!=nil{t.Fatal(e)}
		c,e:=s.Poll(state);if e!=nil||c==nil||c.ID!=id||c.Action!=tc[0]{t.Fatal(tc[0])}
		if err:=s.Ack(id,true,"",state);err!=nil{t.Fatal(err)}
		res:=s.Status(context.Background(),id)
		if res.Result==nil||!res.Result.OK||res.Pending!=0{t.Fatal(tc[0])}
	}
}
