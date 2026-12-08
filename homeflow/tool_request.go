package main

import (
	"encoding/json"
	"errors"
	"io"
	"strings"
)

type voiceToolRequest struct {
	Name string
	Args map[string]string
}

// A command must have exactly one unambiguous JSON envelope. The caller
// bounds the reader with MaxBytesReader before invoking this decoder.
func decodeVoiceToolRequest(r io.Reader) (voiceToolRequest, error) {
	var req voiceToolRequest
	bad := errors.New("invalid tool request")
	d := json.NewDecoder(r)
	if t, e := d.Token(); e != nil || t != json.Delim('{') {
		return req, bad
	}
	seen := map[string]bool{}
	for d.More() {
		t, e := d.Token()
		key, ok := t.(string)
		if e != nil || !ok || seen[key] {
			return req, bad
		}
		seen[key] = true
		switch key {
		case "name":
			t, e := d.Token()
			name, ok := t.(string)
			if e != nil || !ok || name == "" || strings.TrimSpace(name) != name {
				return req, bad
			}
			req.Name = name
		case "args":
			t, e := d.Token()
			if e != nil || t != json.Delim('{') {
				return req, bad
			}
			req.Args = make(map[string]string)
			for d.More() {
				t, e := d.Token()
				k, ok := t.(string)
				if e != nil || !ok {
					return req, bad
				}
				if _, exists := req.Args[k]; exists {
					return req, bad
				}
				t, e = d.Token()
				v, ok := t.(string)
				if e != nil || !ok {
					return req, bad
				}
				req.Args[k] = v
			}
			if t, e := d.Token(); e != nil || t != json.Delim('}') {
				return req, bad
			}
		default:
			return req, bad
		}
	}
	if t, e := d.Token(); e != nil || t != json.Delim('}') || !seen["name"] {
		return req, bad
	}
	// Reading to EOF also detects an over-limit tail, rather than silently
	// executing a valid prefix of an oversized request.
	if _, e := d.Token(); e != io.EOF {
		return req, bad
	}
	return req, nil
}

// Only an exact, single opaque ID is accepted. Reject duplicate keys,
// unexpected fields, alternate casing, malformed values and trailing JSON.
func decodeScreenRequestID(r io.Reader)(string,error){
 bad:=errors.New("invalid screen request")
 d:=json.NewDecoder(r)
 if t,e:=d.Token();e!=nil||t!=json.Delim('{'){return "",bad}
 if t,e:=d.Token();e!=nil||t!="id"{return "",bad}
 t,e:=d.Token();id,ok:=t.(string)
 if e!=nil||!ok||len(id)!=32{return "",bad}
 for _,c:=range id{if !(c>='0'&&c<='9'||c>='a'&&c<='f'){return "",bad}}
 if t,e:=d.Token();e!=nil||t!=json.Delim('}'){return "",bad}
 if _,e:=d.Token();e!=io.EOF{return "",bad}
 return id,nil
}
