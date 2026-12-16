package main

import (
	"encoding/json"
	"io"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
)

var voiceClipName = regexp.MustCompile(`^packs/[a-z0-9_-]+/[a-zA-Z0-9_-]+\.wav$`)

// Authenticated local bootstrap for the browser's private IndexedDB. No directory listing.
func (c *homeCore) voiceImport(w http.ResponseWriter, r *http.Request) {
	peer, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil || !net.ParseIP(peer).IsLoopback() || c.stateDir == "" || r.URL.RawQuery != "" {
		http.Error(w, "Forbidden", http.StatusForbidden)
		return
	}
	var req struct { Name string `json:"name"` }
	dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 512))
	dec.DisallowUnknownFields()
	if dec.Decode(&req) != nil || dec.Decode(new(any)) != io.EOF ||
		(req.Name != "catalog.json" && !voiceClipName.MatchString(req.Name)) {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		return
	}
	root := filepath.Join(c.stateDir, "Voice-v1")
	path := filepath.Join(root, req.Name)
	for dir := filepath.Dir(path); ; dir = filepath.Dir(dir) {
		fi, err := os.Lstat(dir)
		if err != nil || !fi.IsDir() || fi.Mode().Perm()&0077 != 0 {
			http.NotFound(w, r)
			return
		}
		if dir == root { break }
	}
	data, err := privateUIFile(path, 8_000_000)
	if err != nil {
		http.NotFound(w, r)
		return
	}
	if req.Name != "catalog.json" {
		if len(data)<44 || string(data[:4])!="RIFF" || string(data[8:12])!="WAVE" {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type","audio/wav")
	}
	_, _ = w.Write(data)
}
