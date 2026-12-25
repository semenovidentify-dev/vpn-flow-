#!/usr/bin/env python3
"""Read-only inventory of address dependencies; never print config contents or keys."""
import argparse, ipaddress, json, os, re, subprocess
from pathlib import Path

UNITS=("docker.service","ghostlane-mts.service","obhodus-reserve-ktalk.service","obhodus-reserve-dion.service","obhodus-manager.service","nginx.service","obhodus-cert-renew.timer")
EXACT=("/etc/ghostlane-rtc/mts.yaml","/etc/netplan/50-cloud-init.yaml","/etc/nftables.conf","/etc/ssh/sshd_config","/etc/nginx/conf.d/obhodus-https.conf","/etc/nginx/conf.d/obhodus-acme.conf","/etc/obhodus-adguard/amn.nft","/etc/systemd/system/obhodus-cert-renew.service")
GLOBS=("/etc/netplan/*.yaml","/etc/ssh/sshd_config.d/*.conf","/etc/nginx/conf.d/*.conf","/etc/letsencrypt/renewal/*.conf","/etc/ghostlane-rtc/*.yaml","/opt/obhodus-reserve338/*.yaml","/opt/obhodus-reserve338/*.sh","/etc/systemd/system/ghostlane*.service","/etc/systemd/system/obhodus*.service","/etc/systemd/system/obhodus*.timer")
def invoke(*a):
    try:
        p=subprocess.run(a,capture_output=True,text=True,timeout=10)
        return p.stdout if p.returncode==0 else None
    except (OSError,ValueError,subprocess.SubprocessError): return None
def public(a):
    try:
        ip=ipaddress.IPv4Address(a)
        return ip.is_global and not ip.is_multicast and not ip.is_reserved
    except (ValueError,TypeError):return False
def parse_json(s,default):
    try:return json.loads(s)
    except (ValueError,TypeError):return default
def list_refs(ip,paths):
    pattern=re.compile(rb"(?<![0-9.])"+re.escape(ip.encode())+rb"(?![0-9.])")
    result=[]
    for p in sorted(set(paths)):
        try:
            if not p.is_file() or p.is_symlink() or p.stat().st_size>1024*1024:continue
            if pattern.search(p.read_bytes()):result.append(str(p))
        except OSError:continue
    return result
def bindings(raw):
    obj=parse_json(raw,{})
    if not isinstance(obj,dict):return []
    result=[]
    for port,items in obj.items():
        if not re.fullmatch(r"[0-9]{1,5}/(?:tcp|udp)",port) or not isinstance(items,list):continue
        for b in items:
            if not isinstance(b,dict):continue
            host=b.get("HostIp",""); hp=b.get("HostPort","")
            try:
                if host:ipaddress.ip_address(host)
                if not hp.isdigit() or not 1<=int(hp)<=65535:continue
            except (ValueError,AttributeError):continue
            result.append({"container_port":port,"host_ip":host or "*","host_port":int(hp)})
    return result
def nginx_flags(config):
    if config is None:return {"confirmed":False}
    return {"confirmed":True,"mtls_required":bool(re.search(r"(?m)^\s*ssl_verify_client\s+on\s*;",config)),"client_ca":bool(re.search(r"(?m)^\s*ssl_client_certificate\s+[^;]+;",config)),"loopback_upstream":bool(re.search(r"(?m)^\s*proxy_pass\s+http://127\.0\.0\.1:8790\s*;",config)),"basic_auth_forwarded":bool(re.search(r"(?m)^\s*proxy_set_header\s+Authorization\s+\$http_authorization\s*;",config))}
def snapshot(run=invoke,root=Path("/")):
    routes=parse_json(run("ip","-j","-4","route","get","1.1.1.1"),[])
    ip=None;dev=None
    if isinstance(routes,list) and len(routes)==1 and isinstance(routes[0],dict):
        src=routes[0].get("prefsrc") or routes[0].get("src")
        if public(src):ip=src
        candidate=routes[0].get("dev")
        if isinstance(candidate,str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,32}",candidate):dev=candidate
    addresses=[]
    a=parse_json(run("ip","-j","-4","addr","show","scope","global"),[])
    if isinstance(a,list):
        for i in a:
            if not isinstance(i,dict):continue
            for v in i.get("addr_info",[]):
                if isinstance(v,dict) and public(v.get("local")):addresses.append(v["local"])
    units={u:(run("systemctl","show",u,"-p","ActiveState","--value") or "unknown").strip() for u in UNITS}
    safe_states={"active","inactive","failed","activating","deactivating","reloading","maintenance"}
    units={u:s if s in safe_states else "unknown" for u,s in units.items()}
    files=[root/p.lstrip("/") for p in EXACT]
    for g in GLOBS: files.extend(root.glob(g.lstrip("/")))
    try:
        p=root/"etc/nginx/conf.d/obhodus-https.conf"; conf=p.read_text() if p.is_file() and not p.is_symlink() and p.stat().st_size<100000 else None
    except (OSError,UnicodeError):conf=None
    return {"default_ipv4":ip,"default_interface":dev,"assigned_public_ipv4":sorted(set(addresses)),
            "services":units,"amnezia_bindings":bindings(run("docker","inspect","-f","{{json .HostConfig.PortBindings}}","amnezia-awg2")),
            "manager_nginx":nginx_flags(conf),"old_ipv4_refs":list_refs(ip,files) if ip else [],"scope":"known text configs only; no router/client access"}
if __name__=="__main__":
    print(json.dumps(snapshot(),indent=2,ensure_ascii=False))
