#!/usr/bin/env python3
"""Apply a minimal, read-only session snapshot to the audited upstream revision.
Run from an upstream olcRTC checkout; never on the production VPS.
"""
import pathlib
import subprocess

BASE="ae7455145c62294094c551569fae4165823b6ed2"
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
    meter=replace(meter,'Total StatsDirection            \x60json:"total"\x60','Total StatsDirection            \x60json:"total"\x60\n\tSessions *map[string]int \x60json:"sessions,omitempty"\x60')
    meter=replace(meter,"statsHandler(link func() LinkState) http.Handler","statsHandler(link func() LinkState, sessions ...func() *map[string]int) http.Handler")
    meter=replace(meter,"\t\tbody.Link = link()","\t\tbody.Link = link()\n\t\tif len(sessions) == 1 { body.Sessions = sessions[0]() }")
    server=(root/"server.go").read_text()
    server=replace(server,"s.meter.statsHandler(s.LinkState)","s.meter.statsHandler(s.LinkState, s.onlineByKey)")
    extra="""package server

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

import "testing"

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
"""
    (root/"meter.go").write_text(meter)
    (root/"server.go").write_text(server)
    (root/"manager_online.go").write_text(extra)
    (root/"manager_online_test.go").write_text(test)
    subprocess.run(["gofmt","-w",*[str(root/p) for p in ("meter.go","server.go","manager_online.go","manager_online_test.go")]],check=True)

if __name__=="__main__": main()
