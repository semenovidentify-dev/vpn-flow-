// SPDX-License-Identifier: Apache-2.0
// Experimental integration seam. Not wired to Android or production.
package awglab

import (
 "context"
 "errors"
 "net"
 "net/netip"
 "sync"

 "github.com/amnezia-vpn/amneziawg-go/v3/conn"
 "github.com/amnezia-vpn/amneziawg-go/v3/device"
 "github.com/amnezia-vpn/amneziawg-go/v3/tun/netstack"
)

// ProtectedBind admits sockets only after the owner has protected and bound
// them to the selected physical Android Network. The callback must run before
// returning receive functions, including after any native rebind. It must not
// retain FDs. Never replace the callback with a no-op on Android.
type ProtectedBind struct {
 conn.Bind
 protect func(conn.Bind, []conn.ReceiveFunc) error
}

func NewProtectedBind(base conn.Bind, protect func(conn.Bind) error) (*ProtectedBind, error) {
 if base == nil || protect == nil { return nil, errors.New("missing socket protection") }
 return &ProtectedBind{Bind: base, protect: func(b conn.Bind,_ []conn.ReceiveFunc)error{return protect(b)}}, nil
}

// NewProtectedBindWithReceivers is used by Android to prove precisely which
// families the native bind opened; it must protect every active descriptor.
func NewProtectedBindWithReceivers(base conn.Bind, protect func(conn.Bind,[]conn.ReceiveFunc)error)(*ProtectedBind,error){
 if base==nil||protect==nil{return nil,errors.New("missing socket protection")}
 return &ProtectedBind{Bind:base,protect:protect},nil
}

func (b *ProtectedBind) Open(port uint16) ([]conn.ReceiveFunc, uint16, error) {
 funcs, assigned, err := b.Bind.Open(port)
 if err != nil { return nil, 0, err }
 if err := b.protect(b.Bind, funcs); err != nil {
  _ = b.Bind.Close()
  return nil, 0, errors.New("physical socket protection failed")
 }
 return funcs, assigned, nil
}

type NetstackConfig struct {
 Addresses []netip.Addr
 DNS []netip.Addr
 MTU int
 // Trusted in-memory UAPI converted by the future official config parser.
 // Never external CLI commands, never persist or report this value in logs.
 UAPI string
}

// Session implements an internal network stack, not android.net.VpnService.
// The future Android adapter owns the sole TUN/HEV bridge, chooses this
// session only by an explicit selected profile, and joins Close before
// handing ownership to another engine.
type Session struct {
 mu sync.RWMutex
 dev *device.Device
 net *netstack.Net
 closed bool
}

func NewSession(ctx context.Context, cfg NetstackConfig, bind *ProtectedBind) (*Session, error) {
 if bind == nil || cfg.UAPI == "" || len(cfg.Addresses) == 0 || cfg.MTU < 576 || cfg.MTU > 9000 {
  return nil, errors.New("invalid AWG session configuration")
 }
 for _, a := range append(append([]netip.Addr(nil), cfg.Addresses...),cfg.DNS...) {
  if !a.IsValid() || a.IsUnspecified() || a.IsMulticast() { return nil, errors.New("invalid stack address") }
 }
 if err := ctx.Err(); err != nil { return nil,err }
 tun, stack, err := netstack.CreateNetTUN(cfg.Addresses, cfg.DNS, cfg.MTU)
 if err != nil { return nil, errors.New("cannot establish internal AWG stack") }
 d := device.NewDevice(tun, bind, device.NewLogger(device.LogLevelSilent, ""))
 if err := d.IpcSet(cfg.UAPI); err != nil {
  d.Close();return nil, errors.New("AWG native config rejected")
 }
 if err := d.Up(); err != nil {
  d.Close();return nil, errors.New("AWG transport start failed")
 }
 if err := ctx.Err(); err != nil {
  d.Close();return nil,err
 }
 return &Session{dev:d,net:stack},nil
}

func (s *Session) DialContext(ctx context.Context, network, addr string) (net.Conn,error) {
 s.mu.RLock()
 if s.closed { s.mu.RUnlock();return nil,net.ErrClosed }
 stack:=s.net
 s.mu.RUnlock()
 // No native direct or system DNS fallback; DNS and TCP/UDP use the stack.
 switch network {
 case "tcp","tcp4","tcp6","udp","udp4","udp6":
  return stack.DialContext(ctx,network,addr)
 default:return nil,errors.New("unsupported stack dial network")
 }
}
func (s *Session) Close(){
 s.mu.Lock()
 defer s.mu.Unlock()
 if s.closed{return}
 s.closed=true
 s.dev.Close()
}
