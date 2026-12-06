package main

import (
 "context"
 "sync"
 "time"
)

// Each real UI document has its own ID. An explicit pagehide is followed
// by an eight-second grace period; reloads and other tabs cancel shutdown.
// Passive/hidden tabs are never expired on a heartbeat: Chrome can freeze
// them for an arbitrary period. The native Quit menu is the fallback if
// a crashed browser cannot deliver pagehide.
const tabCloseGrace=8*time.Second
type tabLifecycle struct{
 mu sync.Mutex
 tabs map[string]bool
 closedAt time.Time
 exiting bool
}
func (s *tabLifecycle) update(id string,opened bool,now time.Time)bool{
 s.mu.Lock();defer s.mu.Unlock()
 if s.exiting{return false}
 if s.tabs==nil{s.tabs=make(map[string]bool)}
 if opened{
  if !s.tabs[id]&&len(s.tabs)>=128{return false}
  s.tabs[id]=true;s.closedAt=time.Time{};return true
 }
 // Unknown or duplicate close cannot arm or extend a shutdown.
 if !s.tabs[id]{return true}
 delete(s.tabs,id)
 if len(s.tabs)==0{s.closedAt=now}
 return true
}
func (s *tabLifecycle) due(now time.Time)bool{
 s.mu.Lock();defer s.mu.Unlock()
 if s.exiting||len(s.tabs)!=0||s.closedAt.IsZero()||now.Sub(s.closedAt)<tabCloseGrace{return false}
 s.exiting=true
 return true
}
func (s *tabLifecycle) loop(ctx context.Context,exit func()){
 ticker:=time.NewTicker(250*time.Millisecond);defer ticker.Stop()
 for{select{case <-ctx.Done():return;case now:=<-ticker.C:if s.due(now){exit();return}}}
}
func validTabID(id string)bool{
 if len(id)!=32{return false}
 for _,r:=range id{if !(r>='0'&&r<='9'||r>='a'&&r<='f'){return false}}
 return true
}
