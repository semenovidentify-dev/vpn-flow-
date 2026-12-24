#!/usr/bin/env python3
"""Stage 2: explicit private DNS address for Amnezia, no global DNS rewrite.

Only packets from the installed Amnezia AWG2 Docker container's exact IPv4
on its confirmed bridge, destined to that bridge's private gateway port 53,
are redirected to the existing isolated AdGuard Home. Other DNS requests,
host DNS, public ports, container config, VPN cores and routes remain intact.
"""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import time

NAME="obhodus-adguard"
GUARD="obhodus-adguard-amnezia-guard"
TABLE="obhodus_adguard_amn"
STATE=Path("/var/lib/obhodus-adguard")
CONF=STATE/"AdGuardHome.yaml"
NFTCONF=Path("/etc/obhodus-adguard/amn.nft")
UNIT=Path("/etc/systemd/system/"+GUARD+".service")
DROPIN=Path("/etc/systemd/system/"+NAME+".service.d/10-amnezia-guard.conf")
PORT=53535
CONTAINER="amnezia-awg2"
BRIDGE="amn0"
GUARDED=("ghostlane-mts","obhodus-reserve-ktalk","obhodus-reserve-dion","obhodus-manager")
def run(*args,check=True,**kw):
    return subprocess.run(args,check=check,**kw)
def output(*args):
    return run(*args,capture_output=True,text=True).stdout.strip()

def private_ipv4(s):
    ip=ipaddress.IPv4Address(s)
    if not any(ip in ipaddress.IPv4Network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):
        raise ValueError("not RFC1918")
    return ip

def topology():
    ipj=json.loads(output("ip","-j","-4","addr","show","dev",BRIDGE))
    host_candidates=[(private_ipv4(x["local"]),int(x["prefixlen"])) for it in ipj for x in it["addr_info"] if x["family"]=="inet" and x["scope"]=="global"]
    if len(host_candidates)!=1:
        raise ValueError("ambiguous amn0 private IPv4")
    gateway,prefix=host_candidates[0]
    net=ipaddress.IPv4Network(f"{gateway}/{prefix}",strict=False)
    if prefix<24:
        raise ValueError("unexpected broad Amnezia bridge")
    networks=json.loads(output("docker","inspect","--format","{{json .NetworkSettings.Networks}}",CONTAINER))
    candidates=[(n,v) for n,v in networks.items() if v.get("Gateway")==str(gateway)]
    if len(candidates)!=1:
        raise ValueError("container is not attached to the confirmed amn0 bridge")
    name,v=candidates[0];source=private_ipv4(v["IPAddress"])
    if source not in net or source==gateway or source in (net.network_address,net.broadcast_address) or v["IPPrefixLen"]!=prefix:
        raise ValueError("unexpected source address")
    network_driver=output("docker","network","inspect","--format","{{.Driver}}",name)
    if network_driver!="bridge":
        raise ValueError("not a Docker bridge")
    # Read only PID and start timestamp, never container environment/config.
    pid=int(output("docker","inspect","--format","{{.State.Pid}}",CONTAINER))
    started=output("docker","inspect","--format","{{.State.StartedAt}}",CONTAINER)
    if pid<=1:
        raise ValueError("Amnezia container not running")
    print(f"PRIVATE_BRIDGE_VERIFIED {gateway}/{prefix}, exact source {source}",flush=True)
    return str(gateway),str(source),pid,started

def rule_text(gateway,source):
    # No redirect for public resolver addresses, no OUTPUT chain, no FORWARD
    # chain, no wildcard bind. Only the explicit private DNS listener.
    return f"""table inet {TABLE} {{
 chain private_dns_prerouting {{
  type nat hook prerouting priority dstnat; policy accept;
  iifname "{BRIDGE}" ip saddr {source} ip daddr {gateway} udp dport 53 counter redirect to :{PORT}
  iifname "{BRIDGE}" ip saddr {source} ip daddr {gateway} tcp dport 53 counter redirect to :{PORT}
 }}
 chain private_dns_input {{
  type filter hook input priority -100; policy accept;
  ip daddr {gateway} meta l4proto {{ tcp, udp }} th dport {PORT} iifname != "{BRIDGE}" counter drop
  ip daddr {gateway} meta l4proto {{ tcp, udp }} th dport {PORT} ip saddr != {source} counter drop
 }}
}}
"""

def probe(host,port,domain,tcp=False,timeout=4):
    qid=secrets.randbelow(65536)
    q=struct.pack("!HHHHHH",qid,0x100,1,0,0,0)+b"".join(bytes([len(x)])+x.encode("ascii") for x in domain.split("."))+b"\x00\x00\x01\x00\x01"
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as s:
        s.settimeout(timeout);s.connect((host,port))
        if tcp:
            def exact(n):
                b=b""
                while len(b)<n:
                    c=s.recv(n-len(b))
                    if not c:raise RuntimeError("short reply")
                    b+=c
                return b
            s.sendall(struct.pack("!H",len(q))+q)
            b=exact(struct.unpack("!H",exact(2))[0])
        else:
            s.sendall(q);b=s.recv(65535)
    if len(b)<12 or b[:2]!=q[:2]:raise RuntimeError("bad DNS reply")
    _,flags,qd,an,_,_=struct.unpack("!HHHHHH",b[:12])
    if not flags&0x8000 or qd!=1: raise RuntimeError("bad DNS flags")
    return flags&15,an

def health(host,port):
    for tcp in (False,True):
        rc,an=probe(host,port,"example.com",tcp)
        if rc!=0 or an<1:raise RuntimeError("allowed lookup failed")
        if probe(host,port,"doubleclick.net",tcp)!=(3,0):raise RuntimeError("known block rule failed")

def wait_health():
    error=None
    for _ in range(20):
        try: health("127.0.0.1",PORT);return
        except (OSError,RuntimeError) as e:
            error=e;time.sleep(.4)
    raise RuntimeError(f"loopback resolver did not recover: {error}")

def states():
    return {s:run("systemctl","show",s,"-p","MainPID","-p","InvocationID","-p","ActiveState",capture_output=True,text=True,check=False).stdout for s in GUARDED}

def atomic_conf(data):
    st=CONF.stat()
    tmp=CONF.with_name(".AdGuardHome.new-"+secrets.token_hex(4))
    try:
        tmp.write_bytes(data);os.chmod(tmp,st.st_mode&0o777);os.chown(tmp,st.st_uid,st.st_gid)
        os.replace(tmp,CONF)
    finally:
        if tmp.exists():tmp.unlink()

def install():
    if os.geteuid()!=0 or not Path("/run/systemd/system").is_dir():
        raise ValueError("root and systemd required")
    if not CONF.is_file() or CONF.is_symlink() or output("systemctl","is-active",NAME)!="active":
        raise ValueError("private stage1 resolver not active")
    if any(p.exists() or p.is_symlink() for p in (NFTCONF,UNIT,DROPIN)):
        raise ValueError("Amnezia DNS attachment already exists; no changes made")
    if run("nft","list","table","inet",TABLE,capture_output=True,check=False).returncode==0:
        raise ValueError("existing guard table")
    gateway,source,pid,started=topology()
    # Existing stage1 service remains on its original loopback port.
    import yaml
    old=CONF.read_bytes()
    cfg=yaml.safe_load(old)
    if cfg["dns"]["port"]!=PORT or cfg["dns"]["bind_hosts"]!=["127.0.0.1"] or cfg["dns"]["allowed_clients"]!=["127.0.0.1/32"]:
        raise ValueError("unexpected stage1 DNS configuration; no changes made")
    if cfg["http"]["address"]!="127.0.0.1:13000" or cfg["querylog"]["enabled"] or cfg["statistics"]["enabled"]:
        raise ValueError("unexpected stage1 privacy configuration")
    if cfg["dns"].get("fallback_dns"):
        raise ValueError("unexpected unfiltered fallback")
    for p in (53,PORT):
        for typ in (socket.SOCK_STREAM,socket.SOCK_DGRAM):
            with socket.socket(socket.AF_INET,typ) as s:s.bind((gateway,p))
    cfg["dns"]["bind_hosts"]=["127.0.0.1",gateway]
    cfg["dns"]["allowed_clients"]=["127.0.0.1/32",source+"/32"]
    new=yaml.safe_dump(cfg,allow_unicode=True,sort_keys=False).encode()
    rules=rule_text(gateway,source)
    # Syntax and kernel validation before touching service.
    run("nft","-c","-f","-",input=rules,text=True)
    # Ensure all existing services stayed unchanged while preparing.
    before=states()
    backup=Path("/root/obhodus-adguard-amnezia-backup-"+time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3))
    backup.mkdir(mode=0o700);(backup/"AdGuardHome.yaml").write_bytes(old);(backup/"AdGuardHome.yaml").chmod(0o600)
    guard_started=False
    config_changed=False
    try:
        NFTCONF.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        NFTCONF.write_text(rules);NFTCONF.chmod(0o600)
        UNIT.write_text(f"""[Unit]
Description=Guard explicit private Amnezia DNS address
After=docker.service network-online.target
Requires=docker.service
Wants=network-online.target
Before=obhodus-adguard.service
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/sbin/nft -f {NFTCONF}
ExecStop=-/usr/sbin/nft delete table inet {TABLE}
[Install]
WantedBy=multi-user.target
""")
        UNIT.chmod(0o644)
        DROPIN.parent.mkdir(parents=True,exist_ok=True)
        DROPIN.write_text(f"[Unit]\nRequires={GUARD}.service\nAfter={GUARD}.service\n");DROPIN.chmod(0o644)
        run("systemctl","daemon-reload")
        run("systemctl","start",GUARD)
        guard_started=True
        # Apply guard first; only then expose DNS on the private bridge.
        run("systemctl","stop",NAME)
        atomic_conf(new);config_changed=True
        run("systemctl","start",NAME);wait_health()
        # Real test in the actual Docker-container network namespace, without
        # entering its filesystem or printing its environment/config.
        run("nsenter","-t",str(pid),"-n",sys.executable,str(Path(__file__).resolve()),"--probe",gateway,timeout=20)
        # An unapproved host/interface source cannot query this private bind.
        try:
            probe(gateway,PORT,"example.com",timeout=.5)
        except (OSError,RuntimeError):pass
        else:raise RuntimeError("guard accepted unexpected host source")
        if states()!=before or output("docker","inspect","--format","{{.State.StartedAt}}",CONTAINER)!=started:
            raise RuntimeError("existing VPN service changed during DNS attachment")
        run("systemctl","enable",GUARD)
        print(f"AMNEZIA_PRIVATE_DNS_READY {gateway}:53; backup={backup}",flush=True)
        print("Existing VPN container and cores unchanged. Set this private DNS in the Amnezia VPN profile; client test still required.",flush=True)
    except Exception:
        run("systemctl","stop",NAME,check=False)
        if config_changed:atomic_conf(old)
        if DROPIN.exists():DROPIN.unlink()
        run("systemctl","daemon-reload",check=False)
        run("systemctl","disable","--now",GUARD,check=False)
        if UNIT.exists():UNIT.unlink()
        if NFTCONF.exists():NFTCONF.unlink()
        run("nft","delete","table","inet",TABLE,check=False)
        run("systemctl","daemon-reload",check=False)
        run("systemctl","start",NAME,check=False)
        wait_health()
        print("AMNEZIA_DNS_ATTACHMENT_ROLLED_BACK; original loopback resolver restored",flush=True)
        raise

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--install",action="store_true")
    parser.add_argument("--verify-only",action="store_true")
    parser.add_argument("--probe",metavar="PRIVATE_IP")
    a=parser.parse_args()
    if sum((a.install,a.verify_only,a.probe is not None))!=1:parser.error("choose mode")
    if a.probe:
        host=str(private_ipv4(a.probe));health(host,53)
        print("PRIVATE_CONTAINER_DNS_UDP_TCP_ALLOWED_BLOCKED_PASS",flush=True)
    elif a.verify_only:
        g,s,_,_=topology()
        run("nft","-c","-f","-",input=rule_text(g,s),text=True)
        print("AMNEZIA_ATTACHMENT_PREFLIGHT_ONLY",flush=True)
    else:install()

if __name__=="__main__":
    main()
