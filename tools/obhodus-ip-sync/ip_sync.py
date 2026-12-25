#!/usr/bin/env python3
"""One-record IPv4 DDNS updater; no VPN, firewall, interface or certificate writes."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import urllib.parse
import urllib.request

CONFIG=Path("/etc/obhodus-ip-sync/config.json")
TOKEN=Path("/etc/obhodus-ip-sync/token")
UNITS=("docker.service", "ghostlane-mts.service", "obhodus-reserve-ktalk.service", "obhodus-manager.service")

class Problem(Exception):
    pass

def call(*args):
    try:
        return subprocess.run(args,capture_output=True,text=True,timeout=8,check=True).stdout
    except (OSError,ValueError,subprocess.SubprocessError):
        raise Problem("Команда проверки не выполнилась: "+args[0]) from None

def ipv4(value):
    try:
        a=ipaddress.IPv4Address(value)
    except (ValueError, TypeError):
        raise Problem("Неверный IPv4") from None
    if not a.is_global or a.is_multicast or a.is_reserved:
        raise Problem("Не публичный IPv4; DNS не изменён")
    return str(a)

def read_config(path=CONFIG):
    try:
        data=json.loads(path.read_text())
    except (OSError,ValueError):
        raise Problem("Настройте config.json") from None
    if not isinstance(data,dict) or set(data)!={"provider","subdomain"} or data.get("provider")!="duckdns":
        raise Problem("Неизвестный формат конфигурации")
    label=data.get("subdomain")
    if not isinstance(label,str) or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",label):
        raise Problem("Неправильное имя DuckDNS; требуется один поддомен")
    return label

def read_token(path=TOKEN):
    try:
        with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"r") as f:
            s=os.fstat(f.fileno())
            if not stat.S_ISREG(s.st_mode) or s.st_mode&0o077 or s.st_uid!=os.geteuid():
                raise Problem("Токен: требуется обычный файл владельца с режимом 0600")
            token=f.read(256).strip()
    except OSError:
        raise Problem("Файл токена недоступен") from None
    if not re.fullmatch(r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}",token):
        raise Problem("Неверный формат токена")
    return token

def local_ip(run=call):
    try:
        routes=json.loads(run("ip","-j","-4","route","get","1.1.1.1"))
        if len(routes)!=1: raise Problem("Неоднозначный маршрут VPS")
        r=routes[0]; dev=r["dev"]; a=ipv4(r.get("prefsrc") or r.get("src"))
        if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,32}",dev) or dev=="lo":
            raise Problem("Неподходящий сетевой интерфейс")
        entries=json.loads(run("ip","-j","-4","addr","show","dev",dev,"scope","global"))
        ips={v["local"] for e in entries for v in e["addr_info"] if v["family"]=="inet"}
        if a not in ips: raise Problem("IPv4 не назначен интерфейсу")
        return a
    except (ValueError,TypeError,KeyError,IndexError):
        raise Problem("Не удалось определить публичный IPv4 VPS") from None

def dns(host,version,run=call):
    # dig reports DNS status even when it exits zero. REFUSED/SERVFAIL must not
    # masquerade as an empty AAAA result.
    raw=run("dig","@1.1.1.1",host,version,"+time=3","+tries=1","+noall","+comments","+answer")
    m=re.search(r"status:\s*([A-Z]+)",raw)
    if not m or m[1] not in ("NOERROR","NXDOMAIN"):
        raise Problem("DNS недоступен; изменений нет")
    vals=set()
    for line in raw.splitlines():
        p=line.split()
        if len(p)==5 and p[3]==version and p[0].rstrip(".").lower()==host:
            try: vals.add(str(ipaddress.ip_address(p[4])))
            except ValueError: raise Problem("Неожиданный DNS-ответ") from None
        elif len(p)==5 and p[3]=="CNAME":
            raise Problem("Неподдерживаемый CNAME на самом DDNS-адресе")
    return vals

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise Problem("DDNS вернул перенаправление; запрос остановлен")

def update_duck(label,token,address):
    endpoint="https://www.duckdns.org/update?"+urllib.parse.urlencode({"domains":label,"token":token,"ip":address,"verbose":"true"})
    # No proxies or redirects: the account token stays within DuckDNS HTTPS.
    opener=urllib.request.build_opener(NoRedirect(),urllib.request.ProxyHandler({}))
    try:
        with opener.open(endpoint,timeout=12) as result:
            data=result.read(2048).decode("ascii").splitlines()
    except (OSError,ValueError,UnicodeError,Problem):
        raise Problem("Запрос DDNS не удался; токен не выводится") from None
    if len(data)!=4 or data[0]!="OK" or data[1]!=address or data[2] or data[3] not in ("UPDATED","NOCHANGE"):
        raise Problem("DDNS не подтвердил ожидаемый IPv4; проверьте запись и AAAA")
    return data[3]

def evaluate(label,address,apply=False,lookup=dns,updater=update_duck,token_reader=read_token):
    host=label+".duckdns.org"
    before=lookup(host,"A")
    if lookup(host,"AAAA"):
        raise Problem("Есть IPv6-запись; сначала удалите её вручную")
    print("VPS IPv4:",address)
    print("DNS:",", ".join(sorted(before)) or "нет A-записи")
    if before=={address}:
        print("DNS MATCH — ничего менять не нужно")
        return 0
    if not apply:
        print("DNS UPDATE REQUIRED — проверка без изменений")
        return 2
    result=updater(label,token_reader(),address)
    print("DDNS API CONFIRMED:",result)
    after=lookup(host,"A")
    if after!={address}:
        print("DNS PROPAGATION PENDING — повторная проверка в следующем запуске")
        return 3
    if lookup(host,"AAAA"):
        raise Problem("После обновления обнаружена IPv6-запись; требуется проверка")
    print("DNS UPDATED — IPv4 совпадает")
    return 0

def health():
    for unit in UNITS:
        try: state=call("systemctl","is-active",unit).strip()
        except Problem: state="unconfirmed"
        print(unit,state)
    try: print("amnezia-awg2 running:",call("docker","inspect","-f","{{.State.Running}}","amnezia-awg2").strip())
    except Problem: print("amnezia-awg2: unconfirmed")

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("check","sync"),default="check",nargs="?")
    p.add_argument("--config",type=Path,default=CONFIG)
    a=p.parse_args(argv)
    try:
        label=read_config(a.config); address=local_ip()
        result=evaluate(label,address,apply=a.mode=="sync")
        if a.mode=="check": health()
        return result
    except Problem as e:
        print("STOP:",str(e),file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())
