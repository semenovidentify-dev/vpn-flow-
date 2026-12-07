package main

import (
	"context"
	"strings"
	"testing"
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
