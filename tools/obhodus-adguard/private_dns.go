package server

import (
	"context"
	"net"
	"net/netip"
	"os"
	"time"
)

// The only new dial target is a fixed operator-owned loopback resolver.
// This is not a general exemption from the egress/SSRF policy. Neither the
// client nor a configuration file can choose its destination.
const privateDNSPort uint16 = 53535
const privateDNSEndpoint = "127.0.0.1:53535"

func privateDNSOptIn() bool { return os.Getenv("OBHODUS_PRIVATE_DNS") == "1" }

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
