package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestDecodeVoiceToolRequest(t *testing.T) {
	cases := []struct {
		name, body string
		valid      bool
	}{
		{"current_ui", `{"name":"workstation","args":{"action":"folder_open","query":"Загрузки"}}`, true},
		{"args_first", `{"args":{"action":"on"},"name":"display"}`, true},
		{"empty_args", `{"name":"desktop_context","args":{}}`, true},
		{"missing_args_legacy", `{"name":"desktop_context"}`, true},
		{"whitespace", "  {\"name\":\"desktop_context\"}\n\t", true},
		{"duplicate_name", `{"name":"display","name":"open_app"}`, false},
		{"duplicate_args", `{"name":"display","args":{"action":"on"},"args":{"action":"off"}}`, false},
		{"duplicate_arg", `{"name":"display","args":{"action":"on","action":"off"}}`, false},
		{"escaped_duplicate", `{"name":"display","args":{"action":"on","\u0061ction":"off"}}`, false},
		{"second_object", `{"name":"display","args":{"action":"on"}} {"name":"open_app"}`, false},
		{"trailing_garbage", `{"name":"display"}xyz`, false},
		{"trailing_null", `{"name":"display"}null`, false},
		{"unknown_field", `{"name":"display","id":"untrusted"}`, false},
		{"wrong_case", `{"Name":"display"}`, false},
		{"null_envelope", `null`, false},
		{"empty_name", `{"name":""}`, false},
		{"name_whitespace", `{"name":" display "}`, false},
		{"missing_name", `{"args":{}}`, false},
		{"null_name", `{"name":null}`, false},
		{"null_args", `{"name":"display","args":null}`, false},
		{"null_arg", `{"name":"display","args":{"action":null}}`, false},
		{"number_arg", `{"name":"display","args":{"action":1}}`, false},
		{"nested_arg", `{"name":"display","args":{"action":{"x":"on"}}}`, false},
		{"array_args", `{"name":"display","args":[]}`, false},
		{"truncated", `{"name":"display","args":{"action":"on"}`, false},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			q, e := decodeVoiceToolRequest(strings.NewReader(c.body))
			if (e == nil) != c.valid {
				t.Fatalf("valid=%v, error=%v", c.valid, e)
			}
			if c.name == "current_ui" && (q.Name != "workstation" || q.Args["query"] != "Загрузки") {
				t.Fatal("payload changed")
			}
		})
	}
}
func TestDecodeVoiceToolRequestLimit(t *testing.T) {
	prefix := `{"name":"desktop_context"}`
	for _, c := range []struct {
		name, body string
		valid      bool
	}{
		{"exact_limit", prefix + strings.Repeat(" ", 8192-len(prefix)), true},
		{"over_limit_whitespace", prefix + strings.Repeat(" ", 8193-len(prefix)), false},
		{"over_limit_arg", `{"name":"display","args":{"action":"` + strings.Repeat("a", 8192) + `"}}`, false},
	} {
		t.Run(c.name, func(t *testing.T) {
			r := httptest.NewRequest("POST", "/tool", strings.NewReader(c.body))
			_, e := decodeVoiceToolRequest(http.MaxBytesReader(httptest.NewRecorder(), r.Body, 8192))
			if (e == nil) != c.valid {
				t.Fatalf("valid=%v, error=%v", c.valid, e)
			}
		})
	}
}
