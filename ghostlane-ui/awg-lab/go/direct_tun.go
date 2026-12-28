//go:build linux || android

// SPDX-License-Identifier: Apache-2.0
package awglab

import (
 "errors"
 "strconv"
 "strings"
 "sync/atomic"

 "github.com/amnezia-vpn/amneziawg-go/v3/device"
 "github.com/amnezia-vpn/amneziawg-go/v3/tun"
 "golang.org/x/sys/unix"
)

// countedDirectTun wraps the official native TUN without changing routing,
// packet contents, batch sizes, offsets or event behavior. The counter is
// actual bytes accepted by TUN.Write, not encrypted peer rx_bytes (which also
// includes handshakes/keepalives). Positive count proves decrypted IP delivery;
// never reinterpret this as a successful public Internet probe.
type countedDirectTun struct{
 tun.Device
 received atomic.Uint64
 sent atomic.Uint64
}
func(t *countedDirectTun)Write(bufs [][]byte,offset int)(int,error){
 n,e:=t.Device.Write(bufs,offset)
 if n>0{t.received.Add(uint64(n))}
 return n,e
}

func(t *countedDirectTun)Read(bufs [][]byte,sizes []int,offset int)(int,error){
 n,e:=t.Device.Read(bufs,sizes,offset)
 var sum uint64
 for i:=0;i<n&&i<len(sizes);i++{if sizes[i]>0{sum+=uint64(sizes[i])}}
 if sum>0{t.sent.Add(sum)}
 return n,e
}

// DirectSession is owned by the same global JNI handle as routed AWG;
// no loopback proxy, gVisor netstack or second AWG device is started.
type DirectSession struct{
 dev *device.Device
 tun *countedDirectTun
 closed atomic.Bool
}

// This application supports one peer only. Validate without logging keys.
func directPeerKey(conf string)(device.NoisePublicKey,error){
 var key device.NoisePublicKey
 count:=0
 for _,line:=range strings.Split(conf,"\n"){
  name,value,ok:=strings.Cut(line,"=")
  if !ok||name!="public_key"{continue}
  count++
  if count!=1||key.FromHex(value)!=nil||key.IsZero(){return key,errors.New("invalid direct peer")}
 }
 if count!=1{return key,errors.New("missing direct peer")}
 return key,nil
}

// NewDirectSession consumes the detached duplicate FD even when returning an
// error. It uses the official Android native TUN constructor, not a second
// VpnService. The caller must pass the selected protected Android bind.
func NewDirectSession(fd int,conf string,bind *ProtectedBind)(*DirectSession,error){
 if fd<0{return nil,errors.New("invalid direct TUN")}
 key,err:=directPeerKey(conf)
 if err!=nil||bind==nil{_ =unix.Close(fd);return nil,errors.New("invalid direct settings")}
 // Reject invalid descriptors before handing them to the official constructor.
 ifr,e:=unix.NewIfreq("")
 if e!=nil{_ =unix.Close(fd);return nil,errors.New("cannot inspect direct TUN")}
 if e=unix.IoctlIfreq(fd,unix.TUNGETIFF,ifr);e!=nil||ifr.Uint16()&unix.IFF_TUN==0{
  _ =unix.Close(fd);return nil,errors.New("not a direct TUN")}
 raw,_,e:=tun.CreateUnmonitoredTUNFromFD(fd)
 if e!=nil{_ =unix.Close(fd);return nil,errors.New("cannot establish direct TUN")}
 return newDirectSessionFromTun(raw,conf,key,bind)
}

// Once entered, all exits own and close the TUN through device.Close.
// The test seam accepts an in-process software TUN fixture without requiring
// privileges; production only calls it with the native FD constructor above.
func newDirectSessionFromTun(raw tun.Device,conf string,key device.NoisePublicKey,bind *ProtectedBind)(*DirectSession,error){
 counted:=&countedDirectTun{Device:raw}
 d:=device.NewDevice(counted,bind,device.NewLogger(device.LogLevelSilent,""))
 if e:=d.IpcSet(conf);e!=nil{d.Close();return nil,errors.New("direct AWG config rejected")}
 // Match official Android mobile roaming behavior.
 d.DisableSomeRoamingForBrokenMobileSemantics()
 if e:=d.Up();e!=nil{d.Close();return nil,errors.New("direct AWG start failed")}
 peer:=d.LookupPeer(key)
 if peer==nil{d.Close();return nil,errors.New("direct AWG peer unavailable")}
 // One explicit authenticated readiness trigger. No custom periodic probes.
 peer.SendKeepalive()
 return &DirectSession{dev:d,tun:counted},nil
}

// Use official peer handshake timestamp. Ignore rx_bytes: it includes protocol
// overhead and does not establish that IP payload was delivered.
func directHandshakeMillis(stats string)uint64{
 var sec,nsec uint64
 var secCount,nsecCount int
 for _,line:=range strings.Split(stats,"\n"){
  key,val,ok:=strings.Cut(line,"=");if !ok{continue}
  switch key{
  case "last_handshake_time_sec":
   n,e:=strconv.ParseUint(val,10,64);if e!=nil{return 0}
   sec=n;secCount++
  case "last_handshake_time_nsec":
   n,e:=strconv.ParseUint(val,10,64);if e!=nil||n>=1_000_000_000{return 0}
   nsec=n;nsecCount++
  }
 }
 if secCount!=1||nsecCount!=1||sec==0||sec>(^uint64(0)-999)/1000{return 0}
 return sec*1000+nsec/1_000_000
}
func(d *DirectSession)HandshakeMillis()uint64{
 if d.closed.Load(){return 0}
 stats,err:=d.dev.IpcGet();if err!=nil{return 0}
 return directHandshakeMillis(stats)
}
func(d *DirectSession)ReceivedBytes()uint64{
 if d.closed.Load(){return 0}
 return d.tun.received.Load()
}
func(d *DirectSession)SentBytes()uint64{
 if d.closed.Load(){return 0}
 return d.tun.sent.Load()
}
// Device.Wait is closed only after the actual upstream shutdown joins.
// No network traffic or new goroutine is needed to sample liveness.
func(d *DirectSession)Running()bool{
 if d.closed.Load(){return false}
 select{case <-d.dev.Wait():return false;default:return true}
}
func(d *DirectSession)Close(){
 if d.closed.CompareAndSwap(false,true){d.dev.Close()}
}
