package musicflow

import (
	"io"
	"net/http"
	"net/url"
	"regexp"
	"strings"
)

var cdnPath = regexp.MustCompile(`^/get-music-content/[0-9]+/[a-zA-Z0-9._-]+/([0-9]{2,4}x[0-9]{2,4}|orig)$`)

func favoriteCoverURL(raw string) (string, bool) { return favoriteCoverURLSize(raw, "100") }

func favoriteCoverURLSize(raw, size string) (string, bool) {
	if size != "100" && size != "400" {
		return "", false
	}
	if len(raw) > 1024 {
		return "", false
	}
	u, e := url.Parse(raw)
	if e != nil || u.Scheme != "https" || u.User != nil || u.Port() != "" || u.RawQuery != "" || u.Fragment != "" || u.RawPath != "" || !cdnPath.MatchString(u.Path) || strings.Contains(u.Path, "/../") || strings.Contains(u.Path, "/./") {
		return "", false
	}
	switch u.Host {
	case "avatars.yandex.net", "avatars.mds.yandex.net", "music-avatars.music.yandex.net":
	default:
		return "", false
	}
	// Serve small images rather than downloading a full-size cover for each list row.
	u.Path = u.Path[:strings.LastIndex(u.Path, "/")+1] + size + "x" + size
	return u.String(), true
}
func favoriteCover(client *http.Client, slots chan struct{}, w http.ResponseWriter, r *http.Request) {
	if r.Method != "GET" {
		jsonErr(w, 405, "method not allowed")
		return
	}
	size := r.URL.Query().Get("size")
	if size == "" {
		size = "100"
	}
	target, ok := favoriteCoverURLSize(r.URL.Query().Get("src"), size)
	if !ok {
		jsonErr(w, 400, "invalid cover URL")
		return
	}
	select {
	case slots <- struct{}{}:
		defer func() { <-slots }()
	default:
		jsonErr(w, 429, "cover busy")
		return
	}
	req, e := http.NewRequestWithContext(r.Context(), "GET", target, nil)
	if e != nil {
		jsonErr(w, 400, "invalid cover")
		return
	}
	req.Header.Set("Accept", "image/jpeg,image/png,image/webp")
	res, e := client.Do(req)
	if e != nil {
		jsonErr(w, 502, "cover unavailable")
		return
	}
	defer res.Body.Close()
	typ := strings.Split(res.Header.Get("Content-Type"), ";")[0]
	if res.StatusCode != 200 || (typ != "image/jpeg" && typ != "image/png" && typ != "image/webp") || res.ContentLength > 2<<20 {
		jsonErr(w, 502, "cover unavailable")
		return
	}
	b, e := io.ReadAll(io.LimitReader(res.Body, (2<<20)+1))
	if e != nil || len(b) > 2<<20 || len(b) == 0 || http.DetectContentType(b) != typ {
		jsonErr(w, 502, "invalid cover")
		return
	}
	w.Header().Set("Content-Type", typ)
	w.Write(b)
}
