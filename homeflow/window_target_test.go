package main

import (
	"context"
	"strings"
	"testing"
	"time"
)

func TestWindowTargetNamesGeneric(t *testing.T) {
	for _, query := range []string{"Freeform", "My Unlisted Utility", "com.example.utility", "DaVinci Resolve", "  Xcode  "} {
		names, err := windowTargetNames(query)
		if err != nil {
			t.Fatal(query, err)
		}
		found := false
		for _, name := range names {
			if name == appKey(query) {
				found = true
			}
		}
		if !found {
			t.Fatal(query, names)
		}
	}
	names, err := windowTargetNames("фриформ")
	if err != nil || !strings.Contains(strings.Join(names, ","), "freeform") {
		t.Fatal(names, err)
	}
	for _, query := range []string{"", "/bin/sh", "../Finder", "Safari;open", "Safari\x00", "Safari\t", "Safari\u202e"} {
		if _, err := windowTargetNames(query); err == nil {
			t.Fatalf("accepted unsafe query %q", query)
		}
	}
}

func TestWindowTargetCancelled(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if r := minimizeRunningWindow(ctx, "My Unlisted Utility"); r["ok"] != false {
		t.Fatal("cancelled command accepted", r)
	}
}

func TestWindowActionGateCancelledWait(t *testing.T) {
	gate := make(windowActionGate, 1)
	gate <- struct{}{}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	started := make(chan struct{})
	done := make(chan int, 1)
	called := make(chan struct{}, 1)
	go func() {
		close(started)
		done <- gate.run(ctx, "target", func(context.Context, string) int {
			called <- struct{}{}
			return 0
		})
	}()
	<-started
	cancel()
	select {
	case status := <-done:
		if status != 8 { t.Fatalf("status %d", status) }
	case <-time.After(time.Second):
		t.Fatal("cancelled request failed to return")
	}
	if len(called) != 0 { t.Fatal("cancelled action invoked") }
	<-gate
	if status := gate.run(context.Background(), "fresh", func(_ context.Context, raw string) int {
		if raw != "fresh" { t.Fatal(raw) }
		return 0
	}); status != 0 { t.Fatal(status) }
}

func TestWindowActionGatePreservesNativeOutcome(t *testing.T) {
	gate := make(windowActionGate, 1)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	got := gate.run(ctx, "target", func(c context.Context, _ string) int {
		cancel()
		if c.Err() == nil { t.Fatal("native context not propagated") }
		// If a write already completed, cancellation is not an undo.
		return 0
	})
	if got != 0 { t.Fatal(got) }
}

func TestWindowActionSpec(t *testing.T) {
	for _, tt := range []struct {
		action string
		operation int
		confirmed string
	}{
		{"minimize", 0, "minimized"},
		{"restore", 1, "visible"},
		{"fullscreen", 2, "fullscreen_changed"},
		{"unfullscreen", 3, "fullscreen_changed"},
		{"center", 4, "window_centered"},
		{"tile_left", 5, "window_placed"},
		{"tile_right", 6, "window_placed"},
		{"fill", 7, "window_placed"},
	} {
		op, status, ok := windowActionSpec(tt.action)
		if !ok || op != tt.operation || status != tt.confirmed {
			t.Fatalf("%s: %d %q %v", tt.action, op, status, ok)
		}
	}
	for _, action := range []string{"", "close_window", "focus", "toggle", "FULLSCREEN"} {
		if _, _, ok := windowActionSpec(action); ok {
			t.Fatalf("unexpected native mutation: %q", action)
		}
	}
}

func TestWindowCenterRejectsCancelledAndInvalidTarget(t *testing.T) {
 ctx, cancel := context.WithCancel(context.Background())
 cancel()
 if r := runNativeWindowAction(ctx, "Freeform", "center"); r["ok"] != false { t.Fatal(r) }
 if r := runNativeWindowAction(context.Background(), "/bin/sh", "center"); r["ok"] != false { t.Fatal(r) }
}

func TestWindowPlacementResult(t *testing.T) {
 for _, action := range []string{"tile_left", "tile_right", "fill"} {
  ctx, cancel := context.WithCancel(context.Background())
  cancel()
  if r := runNativeWindowAction(ctx, "Freeform", action); r["ok"] != false { t.Fatal(action, r) }
  if r := runNativeWindowAction(context.Background(), "/bin/sh", action); r["ok"] != false { t.Fatal(action, r) }
 }
 partial := windowActionResult("Freeform", "window_placed", 9)
 if partial["ok"] != false || partial["status"] != "window_change_unconfirmed" { t.Fatal(partial) }
 confirmed := windowActionResult("Freeform", "window_placed", 0)
 if confirmed["ok"] != true || confirmed["status"] != "window_placed" { t.Fatal(confirmed) }
}
