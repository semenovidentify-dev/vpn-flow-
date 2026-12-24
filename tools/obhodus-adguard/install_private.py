#!/usr/bin/env python3
"""Stage 1: a private, isolated AdGuard Home resolver on the German egress.

No VPN, existing resolver, Docker, firewall or routes are changed. This stage
does not yet connect client VPN traffic to the new resolver.
"""
import argparse
import hashlib
import json
import os
import pathlib
import platform
import pwd
import secrets
import shutil
import socket
import statistics
import struct
import subprocess
import tarfile
import tempfile
import threading
import time

VERSION = "v1.0.3"
# Filled from the official release asset digest after the isolated CI gate.
PINNED_ARCHIVE_SHA256 = {"amd64": "a0c599480f511178abec1fe1c05a7a7656a9772611618f1968243bd62ccabd2e"}
REPO = "https://api.github.com/repos/AdguardTeam/AdGuardHome/releases/tags/"
FILTER_URL = "https://adguardteam.github.io/AdGuardSDNSFilter/Filters/filter.txt"
DNS_PORT = 53535
ADMIN_PORT = 13000
NAME = "obhodus-adguard"
OPT = pathlib.Path("/opt/obhodus-adguard")
STATE = pathlib.Path("/var/lib/obhodus-adguard")
UNIT = pathlib.Path("/etc/systemd/system/obhodus-adguard.service")
ADMIN = pathlib.Path("/root/obhodus-adguard-admin.txt")
GUARDED = ("ghostlane-mts", "obhodus-reserve-ktalk", "obhodus-reserve-dion", "obhodus-manager")

def run(*args, check=True, **kwargs):
    return subprocess.run(args, check=check, **kwargs)

def fetch(url, limit, destination=None):
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    # Same bounded IPv4 fetch path used by the user-facing bootstrap. GitHub
    # asset redirects may stall on some VPS IPv6/TLS paths; preserve HTTPS
    # validation and refuse all non-HTTPS redirects.
    result=run("curl","-4","--fail","--silent","--show-error","--location",
               "--proto","=https","--proto-redir","=https","--max-redirs","5",
               "--retry","3","--retry-all-errors","--retry-delay","1",
               "--retry-max-time","120","--connect-timeout","8","--max-time","60",
               "--max-filesize",str(limit),"-A","Obhodus-DNS-Installer/1",url,
               capture_output=True,check=False,timeout=185)
    if result.returncode:
        raise OSError("HTTPS fetch failed after bounded retry: curl exit "+str(result.returncode))
    data=result.stdout
    if len(data)>limit:
        raise ValueError("download too large")
    if destination:
        destination.write_bytes(data)
    return data

def get_binary(work, allow_unpinned=False):
    arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(platform.machine())
    if not arch:
        raise ValueError("unsupported CPU architecture")
    filename = "AdGuardHome_linux_" + arch + ".tar.gz"
    pin = PINNED_ARCHIVE_SHA256.get(arch)
    if allow_unpinned:
        metadata = json.loads(fetch(REPO+VERSION, 2_000_000))
        if metadata.get("tag_name") != VERSION or metadata.get("draft") or metadata.get("prerelease"):
            raise ValueError("not a stable pinned release")
        assets = [a for a in metadata["assets"] if a["name"] == filename]
        if len(assets) != 1:
            raise ValueError("expected release asset missing")
        asset = assets[0]
        expected = asset.get("digest", "")
        if not expected.startswith("sha256:") or len(expected) != 71:
            raise ValueError("official GitHub release digest missing")
        expected = expected[7:].lower()
        if pin is not None and pin != expected:
            raise ValueError("official release digest changed")
    else:
        if not pin or len(pin)!=64:
            raise ValueError("release SHA not pinned for this architecture")
        expected=pin
    archive = work / filename
    url = "https://github.com/AdguardTeam/AdGuardHome/releases/download/" + VERSION + "/" + filename
    try:
        raw = fetch(url, 100*1024*1024, archive)
    except (OSError,subprocess.TimeoutExpired):
        # Official AdGuard release distribution, not a third-party mirror.
        # It may have newer bytes; the exact pinned hash below is mandatory.
        print("GitHub release asset unavailable; trying official AdGuard CDN",flush=True)
        raw = fetch("https://static.adtidy.org/adguardhome/release/"+filename,100*1024*1024,archive)
    actual = hashlib.sha256(raw).hexdigest()
    if expected != actual:
        raise ValueError("archive SHA mismatch")
    print("OFFICIAL_ARCHIVE_SHA256", arch, actual, flush=True)
    target = work / "AdGuardHome"
    with tarfile.open(archive, "r:gz") as tf:
        members = [m for m in tf.getmembers() if pathlib.PurePosixPath(m.name).name == "AdGuardHome" and m.isfile()]
        if len(members) != 1:
            raise ValueError("unexpected archive layout")
        member = members[0]
        if not member.isfile() or not (1_000_000 < member.size < 100*1024*1024):
            raise ValueError("unexpected binary member")
        target.write_bytes(tf.extractfile(member).read())
    target.chmod(0o755)
    print("BINARY_SHA256", arch, hashlib.sha256(target.read_bytes()).hexdigest(), flush=True)
    result = run(str(target), "--version", capture_output=True, text=True, timeout=10)
    if VERSION not in result.stdout + result.stderr:
        raise ValueError("unexpected binary version")
    return target

def config(dns_port, admin_port, upstreams, bootstrap, password_hash, production=False):
    # JSON is a valid YAML representation accepted by AdGuard Home v1.0.3.
    return {
        "schema_version": 35,
        "http": {"address": f"127.0.0.1:{admin_port}", "pprof":{"enabled":False}, "doh":{"insecure_enabled":False}},
        "users": [{"name": "admin", "password": password_hash}] if password_hash else [],
        "dns": {
            "bind_hosts": ["127.0.0.1"], "port":dns_port,
            "allowed_clients":["127.0.0.1/32"], "disallowed_clients":[],
            "upstream_dns":upstreams, "bootstrap_dns":bootstrap, "fallback_dns":[],
            "upstream_mode":"load_balance", "upstream_timeout":"4s",
            "cache_enabled":True, "cache_size":8*1024*1024, "cache_ttl_min":0,"cache_ttl_max":0,
            "cache_optimistic":False, "pending_requests":{"enabled":True},
            "ratelimit":200, "refuse_any":True, "max_goroutines":100,
            "edns_client_subnet":{"enabled":False}, "handle_ddr":False,
            "use_private_ptr_resolvers":False, "hostsfile_enabled":False
        },
        "tls":{"enabled":False,"force_https":False,"port_https":0,"port_dns_over_tls":0,"port_dns_over_quic":0},
        "querylog":{"enabled":False,"file_enabled":False},
        "statistics":{"enabled": False},
        "log":{"enabled":True,"verbose":False},
        "dhcp":{"enabled":False},
        "clients":{"runtime_sources":{"whois":False,"arp":False,"rdns":False,"dhcp":False,"hosts":False}},
        "filtering":{"protection_enabled":True,"filtering_enabled":True,"blocking_mode":"nxdomain","blocked_response_ttl":60,"filters_update_interval":24,"parental_enabled":False,"safebrowsing_enabled":False,"safe_search":{"enabled":False}},
        "filters":[{"enabled": True,"url":FILTER_URL,"name":"AdGuard DNS filter","id":1}] if production else [],
        "whitelist_filters":[],
        "user_rules":["||dns-block-probe.invalid^"] if not production else ["||dns-block-probe.invalid^"]
    }

def write_config(where, conf):
    p=where/"AdGuardHome.yaml"
    p.write_text(json.dumps(conf, indent=2)+"\n")
    p.chmod(0o600)
    return p

def command(binary, where, config_path):
    return (str(binary),"-c",str(config_path),"-w",str(where),"--no-check-update")

def packet(domain, qid=None):
    qid=secrets.randbelow(65536) if qid is None else qid
    wire=b"".join(bytes([len(x)])+x.encode("ascii") for x in domain.rstrip(".").split("."))+b"\x00"
    return struct.pack("!HHHHHH",qid,0x0100,1,0,0,0)+wire+struct.pack("!HH",1,1)

def dns_query(host, port, domain, tcp=False, timeout=3):
    body=packet(domain)
    t0=time.monotonic()
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        sock.connect((host,port))
        if tcp:
            sock.sendall(struct.pack("!H",len(body))+body)
            def exact(n):
                b=b""
                while len(b)<n:
                    c=sock.recv(n-len(b))
                    if not c: raise RuntimeError("short DNS response")
                    b+=c
                return b
            resp=exact(struct.unpack("!H",exact(2))[0])
        else:
            sock.sendall(body)
            resp=sock.recv(65535)
    if len(resp)<12 or resp[:2]!=body[:2]:
        raise RuntimeError("bad DNS response")
    _,flags,qd,an,_,_=struct.unpack("!HHHHHH",resp[:12])
    if not flags & 0x8000 or qd!=1:
        raise RuntimeError("bad DNS flags")
    return flags&15, an, (time.monotonic()-t0)*1000

def wait_dns(port, domain, good=True, timeout=30):
    end=time.monotonic()+timeout
    error=None
    while time.monotonic()<end:
        try:
            rc,an,ms=dns_query("127.0.0.1",port,domain)
            if (good and rc==0 and an>0) or (not good and rc==3):
                return ms
            error=RuntimeError(f"unexpected DNS response rcode={rc} answers={an}")
        except (OSError,RuntimeError) as e:
            error=e
        time.sleep(0.25)
    raise RuntimeError(f"DNS did not become ready: {error}")

def free_port(tcp=True):
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1",0))
        return s.getsockname()[1]

def fake_upstream(sock, stop, hits):
    sock.settimeout(.2)
    while not stop.is_set():
        try: q,addr=sock.recvfrom(65535)
        except socket.timeout: continue
        except OSError: return
        if len(q)<17: continue
        end=12
        while end<len(q) and q[end]:
            end+=q[end]+1
        end+=5
        if end>len(q): continue
        # A deterministic documentation IP, 120s TTL.
        ans=struct.pack("!HHHHHH",struct.unpack("!H",q[:2])[0],0x8180,1,1,0,0)+q[12:end]+b"\xc0\x0c"+struct.pack("!HHIH",1,1,120,4)+socket.inet_aton("192.0.2.42")
        hits.append(1)
        time.sleep(.005)
        sock.sendto(ans,addr)

def isolated_test(binary, root):
    where=root/"test";where.mkdir()
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as upstream:
        upstream.bind(("127.0.0.1",0)); up=upstream.getsockname()[1]
        stop=threading.Event();hits=[]
        th=threading.Thread(target=fake_upstream,args=(upstream,stop,hits),daemon=True); th.start()
        dp,ap=free_port(False),free_port()
        c=write_config(where,config(dp,ap,[f"127.0.0.1:{up}"],[],None))
        run(*command(binary,where,c),"--check-config",timeout=30)
        with open(where/"process.log","wb") as log:
            proc=subprocess.Popen(command(binary,where,c),stdout=log,stderr=log)
            try:
                wait_dns(dp,"warm-fixture.example")
                base=[];cold=[];warm=[]
                for i in range(12):
                    base.append(dns_query("127.0.0.1",up,f"baseline-{i}.example")[2])
                    cold.append(dns_query("127.0.0.1",dp,f"filtered-{i}.example")[2])
                before=len(hits)
                for _ in range(20):
                    warm.append(dns_query("127.0.0.1",dp,"warm-fixture.example")[2])
                assert len(hits)==before, "cache miss during repeated query"
                assert dns_query("127.0.0.1",dp,"dns-block-probe.invalid")[:2]==(3,0)
                assert dns_query("127.0.0.1",dp,"dns-block-probe.invalid",tcp=True)[:2]==(3,0)
                assert len(hits)==before, "blocked name reached upstream"
                print("ISOLATED_LATENCY_MS baseline=%.3f cold_filtered=%.3f cached=%.3f" % tuple(statistics.median(v) for v in (base,cold,warm)),flush=True)
                # Unknown source must not receive answers even on loopback.
                with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as forbidden:
                    forbidden.bind(("127.0.0.2",0));forbidden.settimeout(.4)
                    try:
                        forbidden.sendto(packet("forbidden.example"),("127.0.0.1",dp))
                        forbidden.recvfrom(4096)
                    except socket.timeout: pass
                    else: raise RuntimeError("ACL accepted unapproved source")
                # Upstream outage: cached names stay usable; an uncached name
                # must not silently fall back to another unfiltered resolver.
                stop.set();th.join(timeout=1)
                assert dns_query("127.0.0.1",dp,"warm-fixture.example")[:2]==(0,1)
                try:
                    r=dns_query("127.0.0.1",dp,"uncached-outage.example",timeout=6)
                    if r[0]==0 and r[1]>0: raise RuntimeError("unexpected fallback answer")
                except socket.timeout: pass
                print("ISOLATED_DNS_FILTER_CACHE_ACL_OUTAGE_PASS",flush=True)
            except Exception:
                proc.terminate();proc.wait(timeout=5)
                print((where/"process.log").read_text(errors="replace")[-6000:])
                raise
            finally:
                if proc.poll() is None: proc.terminate();proc.wait(timeout=5)
                stop.set();th.join(timeout=1)

def service_state():
    return {s:run("systemctl","show",s,"-p","MainPID","-p","InvocationID","-p","ActiveState",capture_output=True,text=True,check=False).stdout for s in GUARDED}

def ensure_free_ports():
    for port in (DNS_PORT,ADMIN_PORT):
        for typ in (socket.SOCK_STREAM,socket.SOCK_DGRAM):
            with socket.socket(socket.AF_INET,typ) as s:
                s.bind(("127.0.0.1",port))

def install(binary, work):
    if os.geteuid()!=0 or not pathlib.Path("/run/systemd/system").is_dir():
        raise ValueError("root and systemd required")
    if any(p.exists() or p.is_symlink() for p in (OPT,STATE,UNIT,ADMIN)):
        raise ValueError("existing installation or reserved path; no changes made")
    try:
        pwd.getpwnam(NAME)
    except KeyError: pass
    else: raise ValueError("service user already exists; no changes made")
    ensure_free_ports()
    before=service_state()
    # Store only sanitized PID/service metadata; no key/config contents.
    password=secrets.token_urlsafe(24)
    import crypt
    password_hash=crypt.crypt(password,crypt.mksalt(crypt.METHOD_BLOWFISH))
    if not password_hash.startswith("$2"):
        raise ValueError("bcrypt password hashing unavailable")
    conf=config(DNS_PORT,ADMIN_PORT,["https://dns.quad9.net/dns-query","https://cloudflare-dns.com/dns-query"],["9.9.9.9","1.1.1.1"],password_hash,True)
    dry=work/"production";dry.mkdir()
    c=write_config(dry,conf)
    run(*command(binary,dry,c),"--check-config",timeout=30)
    # Verify official current filter is available before touching the host.
    rules=fetch(FILTER_URL,20*1024*1024)
    if len(rules)<100_000 or b"||" not in rules or b"<html" in rules[:1024].lower():
        raise ValueError("unexpected filter content")
    created_user=False
    try:
        run("useradd","--system","--user-group","--no-create-home","--shell","/usr/sbin/nologin",NAME)
        created_user=True
        OPT.mkdir(mode=0o755);STATE.mkdir(mode=0o700)
        shutil.copy2(binary,OPT/"AdGuardHome");(OPT/"AdGuardHome").chmod(0o755)
        c=write_config(STATE,conf)
        # Preload the same official rulelist in the expected data path.
        fd=STATE/"data"/"filters";fd.mkdir(parents=True)
        (fd/"1.txt").write_bytes(rules)
        account=pwd.getpwnam(NAME)
        for p in [STATE,*STATE.rglob("*")]:
            os.chown(p,account.pw_uid,account.pw_gid)
        unit=f"""[Unit]
Description=Obhodus private DNS (isolated stage)
After=network-online.target
Wants=network-online.target
[Service]
Type=simple
User={NAME}
Group={NAME}
WorkingDirectory={STATE}
ExecStart={OPT}/AdGuardHome -c {c} -w {STATE} --no-check-update
Restart=on-failure
RestartSec=3s
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths={STATE}
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
CapabilityBoundingSet=
UMask=0077
MemoryMax=350M
TasksMax=200
[Install]
WantedBy=multi-user.target
"""
        UNIT.write_text(unit);UNIT.chmod(0o644)
        run("systemctl","daemon-reload")
        run("systemctl","start",NAME)
        wait_dns(DNS_PORT,"example.com",timeout=60)
        wait_dns(DNS_PORT,"dns-block-probe.invalid",False,timeout=10)
        # Check actual official block rule; no YouTube-specific domain hacks.
        wait_dns(DNS_PORT,"doubleclick.net",False,timeout=15)
        if dns_query("127.0.0.1",DNS_PORT,"example.com",tcp=True)[:2][0]!=0:
            raise RuntimeError("TCP DNS probe failed")
        if service_state()!=before:
            raise RuntimeError("existing service state changed during install; rolling back own service")
        # Confirm actual listen addresses. Any wildcard/external address is a failure.
        ss=run("ss","-H","-lntu",capture_output=True,text=True).stdout
        for port in (DNS_PORT,ADMIN_PORT):
            matches=[ln for ln in ss.splitlines() if ln.split()[4].endswith(":"+str(port))]
            if not matches or any(ln.split()[4]!="127.0.0.1:"+str(port) for ln in matches):
                raise RuntimeError("unexpected listen address")
        ADMIN.write_text("SSH loopback admin: 127.0.0.1:"+str(ADMIN_PORT)+"\nuser=admin\npassword="+password+"\n")
        ADMIN.chmod(0o600)
        run("systemctl","enable",NAME)
        print("PRIVATE_ADGUARD_READY 127.0.0.1:"+str(DNS_PORT)+"; existing VPN/DNS/firewall unchanged",flush=True)
    except Exception:
        run("systemctl","disable","--now",NAME,check=False)
        if UNIT.exists(): UNIT.unlink()
        run("systemctl","daemon-reload",check=False)
        for p in (OPT,STATE):
            if p.exists(): shutil.rmtree(p)
        if ADMIN.exists(): ADMIN.unlink()
        if created_user: run("userdel",NAME,check=False)
        print("INSTALL_ABORTED_OWN_SERVICE_ROLLED_BACK",flush=True)
        raise

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--verify-only",action="store_true")
    parser.add_argument("--ci-discover-digest",action="store_true",help="verify official metadata in CI only; never installs")
    parser.add_argument("--install",action="store_true")
    args=parser.parse_args()
    if sum((args.verify_only,args.ci_discover_digest,args.install))!=1:
        parser.error("choose exactly one mode")
    with tempfile.TemporaryDirectory(prefix="obhodus-adguard-") as tmp:
        work=pathlib.Path(tmp)
        binary=get_binary(work,allow_unpinned=args.ci_discover_digest)
        isolated_test(binary,work)
        if args.install: install(binary,work)
        else: print("PREFLIGHT_ONLY_NO_HOST_CHANGES",flush=True)

if __name__=="__main__":
    main()
