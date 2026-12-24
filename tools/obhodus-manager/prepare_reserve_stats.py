#!/usr/bin/env python3
"""Apply a minimal, read-only session and active ring ID snapshot for reserve 0.17.0 to the audited upstream revision.
Run from an upstream olcRTC checkout; never on the production VPS.
"""
import pathlib
import subprocess

BASE="00189effcb03c7a3ca1f5a8d0dc46b8f64283b7e"
def main():
    if subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()!=BASE:
        raise SystemExit("Unexpected upstream revision")
    if subprocess.check_output(["git","status","--porcelain"],text=True).strip():
        raise SystemExit("Use a clean checkout")
    root=pathlib.Path("internal/server")
    def replace(src,old,new):
        if src.count(old)!=1: raise SystemExit("Unexpected source anchor: "+old)
        return src.replace(old,new,1)
    meter=(root/"meter.go").read_text()
    meter=replace(meter,'Total StatsDirection            \x60json:"total"\x60','Total StatsDirection            \x60json:"total"\x60\n\tSessions *map[string]int \x60json:"sessions,omitempty"\x60\n\tRingKeyIDs *[]string \x60json:"ring_key_ids,omitempty"\x60')
    meter=replace(meter,"statsHandler(link func() LinkState) http.Handler","statsHandler(link func() LinkState, inventory ...func(*StatsBody)) http.Handler")
    meter=replace(meter,"\t\tbody.Link = link()","\t\tbody.Link = link()\n\t\tif len(inventory) == 1 { inventory[0](&body) }")
    server=(root/"server.go").read_text()
    server=replace(server,"s.meter.statsHandler(s.LinkState)","s.meter.statsHandler(s.LinkState, s.managerStats)")
    extra="""package server

import "sort"

// managerStats adds only read-only snapshots, on request. The ring is immutable
// after publication, so holding a reference does not block pairing or reload.
func (s *Server) managerStats(body *StatsBody) {
    body.Sessions = s.onlineByKey()
    if s.ring == nil { return }
    ring := s.ring.Ring()
    if ring == nil { return }
    entries := ring.Entries()
    if len(entries) == 0 { return }
    ids := make([]string, 0, len(entries))
    for _, entry := range entries {
        if len(entry.KeyID) != 16 { return }
        ids = append(ids, entry.KeyID)
    }
    sort.Strings(ids)
    body.RingKeyIDs = &ids
}

// onlineByKey reads the existing live session inventory only when /stats
// is requested. It adds no work to packet processing, no timers, no pings.
// A missing key attribution makes the entire online snapshot unavailable,
// rather than reporting a misleading zero. Multiple devices on one key are
// counted as separate sessions; the manager counts distinct key IDs.
func (s *Server) onlineByKey() *map[string]int {
    s.sessMu.RLock()
    defer s.sessMu.RUnlock()
    result := make(map[string]int)
    add := func(sid string) bool {
        if sid == "" { return true }
        kid := s.meter.keyOf(sid)
        if kid == "" { return false }
        result[kid]++
        return true
    }
    if !add(s.sessionID) { return nil }
    for _, peer := range s.peerSessions {
        peer.mu.Lock()
        sid, closed := peer.sessionID, peer.closed
        peer.mu.Unlock()
        if !closed && !add(sid) { return nil }
    }
    return &result
}
"""
    test="""package server

import (
    "encoding/json"
    "fmt"
    "net/http"
    "net/http/httptest"
    "reflect"
    "sort"
    "strings"
    "sync"
    "github.com/openlibrecommunity/olcrtc/internal/crypto"
    "github.com/openlibrecommunity/olcrtc/internal/muxconn"
    "testing"
)

func TestOnlineByKeySnapshot(t *testing.T) {
    s := &Server{meter: newMeter(), peerSessions: map[string]*peerSession{}}
    if got := s.onlineByKey(); got == nil || len(*got) != 0 { t.Fatal("empty snapshot") }
    s.meter.bind("s1", "aaaaaaaaaaaaaaaa")
    s.meter.bind("s2", "aaaaaaaaaaaaaaaa")
    s.meter.bind("s3", "bbbbbbbbbbbbbbbb")
    s.peerSessions["p1"] = &peerSession{sessionID:"s1"}
    s.peerSessions["p2"] = &peerSession{sessionID:"s2"}
    s.peerSessions["p3"] = &peerSession{sessionID:"s3", closed:true}
    s.peerSessions["pending"] = &peerSession{}
    got := s.onlineByKey()
    if got == nil || (*got)["aaaaaaaaaaaaaaaa"] != 2 || len(*got) != 1 { t.Fatalf("unexpected snapshot: %v", got) }
    s.peerSessions["unknown"] = &peerSession{sessionID:"unattributed"}
    if s.onlineByKey() != nil { t.Fatal("incomplete attribution should be unavailable") }
}
func TestOnlineStatsLifecycle(t *testing.T) {
    s := &Server{meter: newMeter(), peerSessions: map[string]*peerSession{}}
    handler := s.meter.statsHandler(func() LinkState { return LinkUp }, s.managerStats)
    read := func() StatsBody {
        t.Helper()
        rec := httptest.NewRecorder()
        handler.ServeHTTP(rec, httptest.NewRequest(http.MethodGet,"/stats",http.NoBody))
        var d StatsBody
        if err:=json.Unmarshal(rec.Body.Bytes(), &d); err!=nil { t.Fatal(err) }
        return d
    }
    if d:=read(); d.Sessions==nil || len(*d.Sessions)!=0 { t.Fatal("empty snapshot must be explicit") }
    p:= &peerSession{}
    s.peerSessions["p"]=p
    if d:=read(); d.Sessions==nil || len(*d.Sessions)!=0 { t.Fatal("pending handshake counted") }
    if !p.setHandshake(handshakeResult{sessionID:"s1"}) { t.Fatal("handshake") }
    if d:=read(); d.Sessions!=nil { t.Fatal("unattributed session should be unknown") }
    s.meter.bind("s1","aaaaaaaaaaaaaaaa")
    s.meter.add("s1",7,9)
    if d:=read(); d.Sessions==nil || (*d.Sessions)["aaaaaaaaaaaaaaaa"]!=1 || d.Total.Up!=7 { t.Fatal("bound session missing") }
    p.closeSnapshot()
    if d:=read(); d.Sessions==nil || len(*d.Sessions)!=0 || d.Total.Down!=9 { t.Fatal("closed session or traffic accounting wrong") }
    delete(s.peerSessions,"p")
    s.meter.bind("s2","bbbbbbbbbbbbbbbb")
    s.peerSessions["p"]=&peerSession{sessionID:"s2"}
    if d:=read(); d.Sessions==nil || (*d.Sessions)["bbbbbbbbbbbbbbbb"]!=1 || len(*d.Sessions)!=1 { t.Fatal("replacement session wrong") }
}
func TestManagerRingIDsTrackCurrentRing(t *testing.T) {
    key1, key2 := strings.Repeat("12", 32), strings.Repeat("ab", 32)
    ring, err := crypto.NewKeyRing([]string{key1,key2},crypto.Server)
    if err != nil { t.Fatal(err) }
    s := &Server{meter: newMeter(), ring:muxconn.NewRingSource(ring)}
    id1, _ := crypto.KeyIDFromHex(key1)
    id2, _ := crypto.KeyIDFromHex(key2)
    want := []string{id1,id2}
    sort.Strings(want)
    handler := s.meter.statsHandler(func() LinkState { return LinkUp }, s.managerStats)
    read := func() StatsBody {
        t.Helper()
        rec := httptest.NewRecorder()
        handler.ServeHTTP(rec, httptest.NewRequest(http.MethodGet,"/stats",http.NoBody))
        if strings.Contains(rec.Body.String(), key1) || strings.Contains(rec.Body.String(), key2) { t.Fatal("raw key leaked") }
        var body StatsBody
        if err:=json.Unmarshal(rec.Body.Bytes(), &body); err!=nil { t.Fatal(err) }
        return body
    }
    if got:=read().RingKeyIDs; got==nil || !reflect.DeepEqual(*got,want) { t.Fatal("ring inventory mismatch") }
    next, err := ring.Reload([]string{key2},crypto.Server)
    if err != nil { t.Fatal(err) }
    s.ring.Swap(next)
    if got:=read().RingKeyIDs; got==nil || !reflect.DeepEqual(*got,[]string{id2}) { t.Fatal("stale ring inventory") }
    s.ring=nil
    if got:=read().RingKeyIDs; got!=nil { t.Fatal("missing ring should be unknown") }
}

func TestOnlineConcurrentSnapshots(t *testing.T) {
    s := &Server{meter: newMeter(), peerSessions: map[string]*peerSession{}}
    var wg sync.WaitGroup
    wg.Add(2)
    go func(){ defer wg.Done(); for i:=0;i<1000;i++ {
        p:=&peerSession{}
        s.sessMu.Lock()
        s.peerSessions["p"]=p
        s.sessMu.Unlock()
        p.setHandshake(handshakeResult{sessionID:"s"})
        s.meter.bind("s","aaaaaaaaaaaaaaaa")
        s.meter.add("s",1,1)
        p.closeSnapshot()
        s.sessMu.Lock()
        delete(s.peerSessions,"p")
        s.sessMu.Unlock()
    }}()
    go func(){ defer wg.Done(); for i:=0;i<1000;i++ {
        d:=s.onlineByKey()
        if d!=nil && ((*d)["aaaaaaaaaaaaaaaa"]>1 || len(*d)>1) { t.Error("invalid session count") }
        _=s.meter.snapshot()
    }}()
    wg.Wait()
}
func BenchmarkManagerStatsSnapshot(b *testing.B) {
    for _, n := range []int{3, 32, 128} {
        keys := make([]string, n)
        for i:=range keys { keys[i] = fmt.Sprintf("%064x",i+1) }
        ring, err := crypto.NewKeyRing(keys, crypto.Server)
        if err != nil { b.Fatal(err) }
        s := &Server{meter:newMeter(),peerSessions:map[string]*peerSession{},ring:muxconn.NewRingSource(ring)}
        for i:=0;i<n;i++ {
            sid:=fmt.Sprintf("session-%d",i)
            kid:=fmt.Sprintf("%016x",i+1)
            s.meter.bind(sid,kid)
            s.meter.add(sid,100,200)
            s.peerSessions[sid]=&peerSession{sessionID:sid}
        }
        for _, online := range []bool{false,true} {
            name:=fmt.Sprintf("peers_%d/legacy",n)
            h:=s.meter.statsHandler(func() LinkState{return LinkUp})
            if online { name=fmt.Sprintf("peers_%d/online",n); h=s.meter.statsHandler(func() LinkState{return LinkUp},s.managerStats) }
            b.Run(name,func(b *testing.B){
                req:=httptest.NewRequest(http.MethodGet,"/stats",http.NoBody)
                b.ReportAllocs()
                b.ResetTimer()
                for i:=0;i<b.N;i++ { h.ServeHTTP(httptest.NewRecorder(),req) }
            })
        }
    }
}
"""
    (root/"meter.go").write_text(meter)
    (root/"server.go").write_text(server)
    (root/"manager_online.go").write_text(extra)
    (root/"manager_online_test.go").write_text(test)
    subprocess.run(["gofmt","-w",*[str(root/p) for p in ("meter.go","server.go","manager_online.go","manager_online_test.go")]],check=True)

if __name__=="__main__": main()
