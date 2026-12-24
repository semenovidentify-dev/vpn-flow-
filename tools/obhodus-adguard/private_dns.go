package server

import (
	"context"
	"net"
	"net/netip"
	"os"
	"path/filepath"
	"syscall"
	"time"
)

// The only new dial target is a fixed operator-owned loopback resolver.
// This is not a general exemption from the egress/SSRF policy. Neither the
// client nor a configuration file can choose its destination.
const privateDNSPort uint16 = 53535
const privateDNSEndpoint = "127.0.0.1:53535"

// A root-owned, read-only operator marker is checked once at process startup.
// The reserve wrapper deliberately sanitizes the environment, and old binaries
// can safely ignore this marker if a Manager trial rolls back.
func privateDNSOptIn(provider string) bool {
	return privateDNSMarker("/etc/obhodus-adguard-optin", provider, 0)
}
func privateDNSMarker(dir, provider string, uid uint32) bool {
	if provider != "mtslink" && provider != "ktalk" { return false }
	owned := func(info os.FileInfo) bool {
		st, ok := info.Sys().(*syscall.Stat_t)
		return ok && st.Uid == uid && info.Mode().Perm()&022 == 0
	}
	d, err := os.Lstat(dir)
	if err != nil || !d.IsDir() || !owned(d) { return false }
	p := filepath.Join(dir, "enable-"+provider)
	f, err := os.Lstat(p)
	if err != nil || !f.Mode().IsRegular() || !owned(f) || f.Size() != 2 { return false }
	b, err := os.ReadFile(p)
	return err == nil && string(b) == "1\n"
}

// The pinned Android HEV TUN advertises 1.1.1.1:53. Only this public
// literal/port pair is intercepted. No other resolver, hostname, DoT/DoH or
// ordinary TCP/UDP flow is redirected.
func isTunDNS(host string, port int) bool {
	addr, err := netip.ParseAddr(host)
	return err == nil && addr.Unmap() == netip.MustParseAddr("1.1.1.1") && port == 53
}

func privateDNSDial(ctx context.Context, network string) (net.Conn, error) {
	dialer := net.Dialer{Timeout: 4 * time.Second}
	return dialer.DialContext(ctx, network, privateDNSEndpoint)
}

// No fallback to a different DNS resolver on NXDOMAIN or service outage.
var privateDNSLookup = &net.Resolver{
	PreferGo: true, StrictErrors: true,
	Dial: func(ctx context.Context, network, _ string) (net.Conn, error) {
		return privateDNSDial(ctx, network)
	},
}
