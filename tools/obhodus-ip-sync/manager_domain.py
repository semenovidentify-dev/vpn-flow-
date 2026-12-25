#!/usr/bin/env python3
"""Stage a domain vhost beside the IP-based Manager, keeping mTLS/Basic Auth."""
import argparse, base64, json, os, re, socket, ssl, subprocess, sys
from pathlib import Path
import ip_sync as sync
ROOT=Path("/etc/nginx/conf.d")
OLD=ROOT/"obhodus-https.conf"
OLD_HTTP=ROOT/"obhodus-acme.conf"
NEW=ROOT/"obhodus-domain-https.conf"
NEW_HTTP=ROOT/"obhodus-domain-acme.conf"
CA="/etc/nginx/obhodus/ca.crt"
CERTBOT="/opt/obhodus-certbot/bin/certbot"
WEBROOT="/var/www/obhodus-acme"
CLIENT_CERT="/root/obhodus-mtls/pixel.crt"
CLIENT_KEY="/root/obhodus-mtls/pixel.key"
MANAGER_PASSWORD=Path("/var/lib/obhodus-manager/password")
class Error(Exception): pass

def domain(value):
    d=value.lower() if isinstance(value,str) else ""
    if len(d)>253 or len(d.split("."))<2 or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",x) for x in d.split(".")) or not re.search("[a-z]",d.split(".")[-1]):
        raise Error("Неверное доменное имя")
    return d

def canonical(s):
    # Deliberately strict: refuse customized configurations rather than loosen
    # their protections. Comments and whitespace alone are not custom settings.
    return re.sub(r"\s+","",re.sub(r"(?m)^[ \t]*#.*$","",s))

def old_https(ip):
    return f"""limit_req_zone $binary_remote_addr zone=obhodus_limit:1m rate=5r/s;
server {{
    listen 443 ssl default_server;
    server_name {ip};
    ssl_certificate /etc/letsencrypt/live/{ip}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/{ip}/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_client_certificate {CA};
    ssl_verify_client on;
    ssl_verify_depth 1;
    ssl_session_tickets off;
    location / {{
        limit_req zone=obhodus_limit burst=15 nodelay;
        proxy_pass http://127.0.0.1:8790;
        proxy_set_header Host 127.0.0.1:8790;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header X-Forwarded-Proto https;
    }}
}}
"""

def http_config(host):
    host=domain(host) if any(c.isalpha() for c in host) else sync.ipv4(host)
    return f"""server {{
    listen 80;
    server_name {host};
    location /.well-known/acme-challenge/ {{ root {WEBROOT}; }}
    location / {{ return 404; }}
}}
"""

def make_https(host):
    host=domain(host)
    return old_https(host).replace("ssl default_server;","ssl;").replace("obhodus_limit","obhodus_domain_limit")

def validate_old(https,http,ip):
    if canonical(https)!=canonical(old_https(ip)) or canonical(http)!=canonical(http_config(ip)):
        raise Error("Действующая конфигурация Manager отличается от проверенного шаблона; ничего не изменено")

def regular_read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>100000:
        raise Error("Неожиданный файл конфигурации")
    return path.read_text()

def run(*args,timeout=20):
    # Only emit a generic error; output of local commands may contain private detail.
    p=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
    if p.returncode:raise Error("Не прошла проверка: "+Path(args[0]).name)
    return p.stdout

def reload(run_command=run):
    run_command("nginx","-t");run_command("systemctl","reload","nginx")

def create(path,content):
    # O_EXCL ensures we never overwrite an existing vhost.
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o644)
    try:
        with os.fdopen(fd,"w") as f:
            f.write(content);f.flush();os.fsync(f.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise

def tls_status(host,client=False,auth=False):
    ctx=ssl.create_default_context()
    if client:ctx.load_cert_chain(CLIENT_CERT,CLIENT_KEY)
    if auth and not client:raise Error("Требуется клиентский сертификат")
    header=""
    if auth:
        password=MANAGER_PASSWORD.read_text().strip()
        if not password or len(password)>256:raise Error("Неожиданный пароль Manager")
        header="Authorization: Basic "+base64.b64encode(("admin:"+password).encode()).decode()+"\r\n"
    try:
        with socket.create_connection(("127.0.0.1",443),timeout=7) as sock:
            with ctx.wrap_socket(sock,server_hostname=host) as stream:
                stream.sendall(f"GET / HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n{header}\r\n".encode())
                first=stream.makefile("rb").readline(1024)
        match=re.fullmatch(rb"HTTP/1\.[01] ([0-9]{3}) [^\r\n]*\r?\n",first)
        if not match:raise Error("Некорректный локальный HTTP-ответ")
        return int(match[1])
    except ssl.SSLCertVerificationError:raise Error("TLS-сертификат имени не прошёл проверку") from None
    except ssl.SSLError:
        if not client:return "tls-rejected"
        raise Error("Ошибка TLS с клиентским сертификатом") from None

def required_tests(host,probe=tls_status):
    no=probe(host,False,False); unauth=probe(host,True,False); yes=probe(host,True,True)
    if no not in (400,403,"tls-rejected") or unauth!=401 or yes!=200:
        raise Error("Проверка mTLS и пароля не прошла")
    return no,unauth,yes

def preflight(host):
    label=sync.read_config()
    if host!=label+".duckdns.org":raise Error("Имя не соответствует настроенному DDNS")
    ip=sync.local_ip()
    if sync.dns(host,"A")!={ip} or sync.dns(host,"AAAA"):raise Error("DNS ещё не указывает на этот VPS")
    validate_old(regular_read(OLD),regular_read(OLD_HTTP),ip)
    for p in (NEW,NEW_HTTP):
        if p.exists() or p.is_symlink():raise Error("Доменный vhost уже существует")
    for p in (Path(CA),Path(CERTBOT),Path(CLIENT_CERT),Path(CLIENT_KEY),MANAGER_PASSWORD,Path(WEBROOT)):
        if not p.exists():raise Error("Отсутствует обязательный компонент прежнего Manager")
    # Verify existing protections, not merely their configuration.
    required_tests(ip)
    run("nginx","-t")
    return ip

def stage(host,preflight_fn=preflight,creator=create,reload_fn=reload,command=run,probe=required_tests):
    preflight_fn(host)
    created=[]
    try:
        creator(NEW_HTTP,http_config(host));created.append(NEW_HTTP)
        reload_fn()
        command(CERTBOT,"certonly","--non-interactive","--webroot","--webroot-path",WEBROOT,"--cert-name",host,"-d",host,timeout=180)
        creator(NEW,make_https(host));created.append(NEW)
        reload_fn()
        probe(host)
    except BaseException:
        for path in reversed(created):path.unlink(missing_ok=True)
        if created:reload_fn()
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("check","stage"))
    p.add_argument("hostname")
    a=p.parse_args()
    try:
        host=domain(a.hostname)
        if os.geteuid()!=0:raise Error("Требуется root")
        if a.mode=="check":
            preflight(host);print("MANAGER DOMAIN PREFLIGHT PASS — ничего не изменено")
        else:
            stage(host);print("MANAGER DOMAIN STAGED — сертификат, mTLS и пароль проверены локально; прежний IP сохранён")
        return 0
    except (Error,sync.Problem,OSError,ValueError,subprocess.SubprocessError) as e:
        print("STOP:",str(e) if isinstance(e,(Error,sync.Problem)) else "Локальная операция не выполнена",file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
