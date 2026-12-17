package main

import (
    "os"
    "testing"

    "github.com/openlibrecommunity/olcrtc/internal/app/session"
)

func TestReserve338(t *testing.T) {
    session.RegisterDefaults()
    for _, name := range []string{"ktalk", "dion"} {
        cfg, err := loadConfig(os.Getenv("FIXTURES") + "/" + name + ".json")
        if err != nil { t.Fatal(err) }
        got := session.ApplyDefaults(cfg.scfg)
        if err := session.Validate(got); err != nil { t.Fatal(err) }
        if got.Provider != name || len(got.KeysHex) != 1 || got.Mode != session.ModeSrv {
            t.Fatal("incorrect carrier, key count or mode")
        }
    }
}
