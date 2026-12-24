#!/usr/bin/env python3
"""Optional egress resolver overlay; run only in audited olcRTC source tree.

Apply after the existing version-specific Manager stats overlay. Does not
change bootstrap DNS, carrier/session, direct-device routing, keyring or API.
No live-server actions are performed by this script.
"""
from pathlib import Path
import subprocess
import sys
BASES={
    "ae7455145c62294094c551569fae4165823b6ed2",
    "00189effcb03c7a3ca1f5a8d0dc46b8f64283b7e",
}
head=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
if head not in BASES:
    raise SystemExit("Unapproved upstream revision")
root=Path("internal/server")
def patch(name,old,new):
    p=root/name
    src=p.read_text()
    if src.count(old)!=1:
        raise SystemExit(" Unexpected source anchor "+name+": "+old)
    p.write_text(src.replace(old,new,1))

# The resolver for provider signalling remains cfg.DNSServer and s.dnsServer.
# Only targetAddrs's lookup is switched when opt-in flag is present.
patch("server.go",
      "\tresolver       protect.Lookup\n",
      "\tresolver       protect.Lookup\n\tprivateEgressDNS bool\n")
patch("server.go",
      "\t\tdnsServer: cfg.DNSServer, resolver: tunnelcore.Resolver(cfg.Resolver, cfg.DNSServer),\n",
      "\t\tdnsServer: cfg.DNSServer, resolver: tunnelcore.Resolver(cfg.Resolver, cfg.DNSServer),\n\t\tprivateEgressDNS: privateDNSOptIn(cfg.Provider),\n")
patch("egress.go",
      "func (s *Server) lookup() protect.Lookup {\n",
      "func (s *Server) lookup() protect.Lookup {\n\tif s.privateEgressDNS && s.socksProxyAddr == \"\" { return privateDNSLookup }\n")
patch("egress.go",
      "func (s *Server) dialDirect(ctx context.Context, request ConnectRequest) (net.Conn, error) {\n",
      "func (s *Server) dialDirect(ctx context.Context, request ConnectRequest) (net.Conn, error) {\n\tif s.privateEgressDNS && isTunDNS(request.Addr, request.Port) {\n\t\treturn privateDNSDial(ctx, \"tcp4\")\n\t}\n")
patch("udp.go", "\tnetwork  string\n\thost     string\n\tendpoint udpwire.Endpoint\n", "\tnetwork  string\n\thost     string\n\tendpoint udpwire.Endpoint\n\tprivateDNS bool\n")
patch("udp.go",
      "\tif viaProxy && !isLiteral(endpoint.Host) {\n",
      """\t// Only the documented Android TUN resolver literal is redirected.
\t// The wire endpoint remains unchanged in serverUDPFlow (and reply).
\tif s.privateEgressDNS && !viaProxy && isTunDNS(endpoint.Host, int(endpoint.Port)) {
\t\treturn udpDialTarget{network: "udp4", host: "127.0.0.1", endpoint: udpwire.Endpoint{Host: "127.0.0.1", Port: privateDNSPort}, privateDNS: true}, nil
\t}
\tif viaProxy && !isLiteral(endpoint.Host) {
""")
# UDP separate dial to fixed address only if resolveUDPTarget chose our local
# endpoint. Client-supplied loopback targets still pass original egress guard.
patch("udp.go",
      "\taddr := net.JoinHostPort(target.host, strconv.Itoa(int(target.endpoint.Port)))\n",
      """\tif s.privateEgressDNS && target.privateDNS {
\t\treturn privateDNSDial(s.udpBaseCtx(), "udp4")
\t}
\taddr := net.JoinHostPort(target.host, strconv.Itoa(int(target.endpoint.Port)))
""")
(root/"private_dns.go").write_text(Path(sys.argv[1]).read_text())
(root/"private_dns_test.go").write_text(Path(sys.argv[2]).read_text())
