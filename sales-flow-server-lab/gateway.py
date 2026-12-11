"""Private loopback gateway for the existing Mac core. Requires external HTTPS/private ACL."""
import argparse, hmac, http.client, json, math, os, re, secrets, socket, ssl, stat, threading, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

class BoundedGateway(ThreadingHTTPServer):
    """Fixed loopback binding, bounded workers, TLS handshake in worker."""
    daemon_threads = True
    request_queue_size = 32

    def __init__(self, port, handler, tls=None, max_workers=16):
        self.tls = tls
        self.slots = threading.BoundedSemaphore(max_workers)
        super().__init__(("127.0.0.1", port), handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            if self.tls is None:
                super().process_request_thread(request, address)
                return
            request.settimeout(5)
            try:
                with self.tls.wrap_socket(request, server_side=True) as secure:
                    super().process_request_thread(secure, address)
            except (OSError, ssl.SSLError):
                self.shutdown_request(request)
        finally:
            self.slots.release()

def tls_context(cert, key):
    if (cert is None) != (key is None):
        raise ValueError("Both TLS certificate and private key required")
    if cert is None:
        return None
    st = key.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise ValueError("TLS key must be a private regular file owned by you")
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(str(cert), str(key))
    return ctx

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def upstream(home, port, path, body=None):
    token = json.loads((home / "secrets.json").read_text())["web_token"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,100}", token):
        raise ValueError("invalid local token")
    base = f"http://127.0.0.1:{port}"
    req = urllib.request.Request(base + path, data=body, headers={"Cookie":"sf_token="+token,
        "Content-Type":"application/json","Origin":base})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(req, timeout=4) as resp:
        raw = resp.read(65537)
        if len(raw)>65536: raise ValueError("oversized")
        return json.loads(raw)

class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, path, port):
        super().__init__("127.0.0.1",port,timeout=4)
        self.path=path
    def connect(self):
        sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        try:
            sock.settimeout(self.timeout)
            sock.connect(str(self.path))
        except BaseException:
            sock.close()
            raise
        self.sock=sock

def upstream_private(home, port, path, body=None):
    """Connect only to the owner's private IPC socket; never fall back to TCP."""
    directory=home.lstat()
    if not stat.S_ISDIR(directory.st_mode) or directory.st_uid!=os.getuid() or directory.st_mode&0o077:
        raise ValueError("private core directory required")
    ipc=home/"remote.sock"
    info=ipc.lstat()
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
        raise ValueError("private IPC socket required")
    secret_path=home/"secrets.json"
    info=secret_path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:
        raise ValueError("private core credentials required")
    token=json.loads(secret_path.read_text())["web_token"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,100}",token):
        raise ValueError("invalid local token")
    if (path,body) not in (("/api/state",None),("/api/diagnostics",None),("/api/engine",b'{"running":false}')):
        raise ValueError("unsupported operation")
    conn=UnixHTTPConnection(ipc,port)
    try:
        conn.request("GET" if body is None else "POST",path,body,
                     {"Cookie":"sf_token="+token,"Content-Type":"application/json",
                      "Origin":f"http://127.0.0.1:{port}","Connection":"close"})
        res=conn.getresponse()
        if res.status!=200: raise ValueError("core request rejected")
        raw=res.read(65537)
        if len(raw)>65536: raise ValueError("oversized")
        return json.loads(raw)
    finally:
        conn.close()

def safe_state(raw):
    counts = raw.get("counts",{}).get("today",{})
    state=raw.get("telegram",{}).get("state")
    mode=raw.get("mode")
    def count(value):
        return value if type(value) is int and 0 <= value <= 2147483647 else 0
    return {"running":raw.get("running") is True,
            "telegram":state if state in ("no_api","starting","need_login","connecting","offline","qr_wait","need_password","online") else "unknown",
            "mode":mode if mode in ("search","approve","auto") else "unknown",
            "found_today":count(counts.get("found")), "sent_today":count(counts.get("sent"))}

def safe_diagnostics(raw):
    """Only numeric aggregate metrics; never relay event text, identities or secrets."""
    def num(value, upper):
        if type(value) not in (int,float) or not math.isfinite(value) or not 0 <= value <= upper:
            return None
        return value
    metrics = raw.get("latency_seconds",{})
    out = {}
    for key in ("publish_to_detect","analyze","notify","send_and_confirm","publish_to_confirmed"):
        value=metrics.get(key,{})
        n=value.get("n",0)
        if type(n) is not int or not 0 <= n <= 10000000: n=0
        out[key]={"n":n,"p50":num(value.get("p50"),8640000) if n else None,
                  "p95":num(value.get("p95"),8640000) if n else None}
    return {"uptime_s":num(raw.get("uptime_s"),315360000),
            "rss_mb":num(raw.get("rss_mb"),1000000),
            "cpu_avg_percent":num(raw.get("cpu_avg_percent"),10000),
            "latency_seconds":out}

def handler_factory(token, call):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def setup(self):
            super().setup()
            self.connection.settimeout(6)
        def reply(self,status,data):
            raw=json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        def dispatch(self,method):
            headers=self.headers.get_all("Authorization") or []
            if len(headers)!=1 or not hmac.compare_digest(headers[0].encode(),("Bearer "+token).encode()):
                return self.reply(401,{"error":"unauthorized"})
            if self.headers.get("Origin") or self.headers.get("Transfer-Encoding") or self.headers.get("Expect"):
                return self.reply(403,{"error":"not allowed"})
            try:
                if method=="GET" and self.path in ("/v1/status","/v1/diagnostics"):
                    if self.headers.get_all("Content-Length") not in (None,["0"]):
                        return self.reply(400,{"error":"unexpected body"})
                    if self.path=="/v1/diagnostics":
                        return self.reply(200,safe_diagnostics(call("/api/diagnostics")))
                    return self.reply(200,safe_state(call("/api/state")))
                if method=="POST" and self.path=="/v1/stop":
                    if (self.headers.get_all("Content-Length")!=["2"] or
                        self.headers.get("Content-Type")!="application/json" or self.rfile.read(2)!=b"{}"):
                        return self.reply(400,{"error":"invalid body"})
                    if call("/api/engine",b'{"running":false}').get("running") is not False:
                        raise ValueError("not confirmed")
                    return self.reply(200,{"running":False})
                return self.reply(404,{"error":"not found"})
            except Exception:
                return self.reply(503,{"error":"local core unavailable"})
        def do_GET(self): self.dispatch("GET")
        def do_POST(self): self.dispatch("POST")
    return Handler

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--home",type=Path,default=Path.home()/"Library/Application Support/SalesFlowServerLab")
    p.add_argument("--token-file",type=Path,default=Path.home()/".salesflow-remote/token")
    p.add_argument("--core-port",type=int,default=47824)
    p.add_argument("--port",type=int,default=47823)
    p.add_argument("--tls-cert",type=Path)
    p.add_argument("--tls-key",type=Path)
    p.add_argument("--init-token",action="store_true")
    a=p.parse_args()
    if a.init_token:
        a.token_file.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        fd=os.open(a.token_file,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w") as file: file.write(secrets.token_urlsafe(32)+"\n")
        print("Private pairing token created:",a.token_file)
        return
    if a.token_file.is_symlink() or a.token_file.stat().st_mode & 0o077:
        raise ValueError("private token file required")
    token=a.token_file.read_text().strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,100}",token): raise ValueError("bad token")
    tls = tls_context(a.tls_cert,a.tls_key)
    with BoundedGateway(a.port,handler_factory(token,lambda path,body=None:upstream_private(a.home,a.core_port,path,body)),tls=tls) as server:
        print("Sales Flow remote gateway: loopback only; TLS "+("enabled" if tls else "disabled"),flush=True)
        server.serve_forever()
if __name__=="__main__": main()
