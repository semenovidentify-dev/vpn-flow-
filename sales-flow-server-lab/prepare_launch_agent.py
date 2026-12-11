"""Prepare a private per-user macOS launch agent. Never execute launchctl automatically."""
import argparse
import os
import plistlib
import stat
import sys
from pathlib import Path

LABEL = "media.semenov.salesflow.gateway"

def private_dir(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise ValueError(f"Directory must be owned by you and private (0700): {path}")

def exclusive_write(path, data, mode=0o600):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    with os.fdopen(fd,"wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())

def build_plist(python, script, core_home, token_file, log, core_port=47824, port=47823, tls_cert=None, tls_key=None):
    paths = [python, script, core_home, token_file, log]
    if any(not p.is_absolute() for p in paths):
        raise ValueError("Absolute paths required")
    if not all(type(p) is int and 1024 <= p <= 65535 for p in (core_port,port)) or port == core_port:
        raise ValueError("Distinct non-privileged ports required")
    args=[str(python),str(script),"--home",str(core_home),
          "--token-file",str(token_file),"--core-port",str(core_port),"--port",str(port)]
    if (tls_cert is None) != (tls_key is None):
        raise ValueError("Both TLS paths required")
    if tls_cert is not None:
        if not tls_cert.is_absolute() or not tls_key.is_absolute():
            raise ValueError("Absolute TLS paths required")
        args += ["--tls-cert",str(tls_cert),"--tls-key",str(tls_key)]
    return {
        "Label":LABEL,
        "ProgramArguments":args,
        "RunAtLoad":True,
        "KeepAlive":True,
        "ThrottleInterval":15,
        "ProcessType":"Background",
        "WorkingDirectory":str(script.parent),
        "StandardOutPath":str(log),
        "StandardErrorPath":str(log),
        "Umask":0o077
    }

def prepare(home, python, source, core_home, core_port=47824, port=47823, tls_cert=None, tls_key=None):
    state = home / ".salesflow-remote"
    private_dir(state)
    token_file = state / "token"
    st = token_file.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise ValueError("Token must be a private regular file owned by you")
    import re
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,100}",token_file.read_text().strip()):
        raise ValueError("Invalid pairing token")
    agents = home / "Library" / "LaunchAgents"
    agents.mkdir(parents=True,exist_ok=True)
    st = agents.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o022:
        raise ValueError("Unsafe LaunchAgents directory")
    script = state / "gateway.py"
    log = state / "gateway.log"
    plist = agents / (LABEL + ".plist")
    if any(p.exists() or p.is_symlink() for p in (script,log,plist)):
        raise FileExistsError("Existing installation; stop and remove only the old lab files first")
    config = build_plist(python,script,core_home,token_file,log,core_port,port,tls_cert,tls_key)
    created=[]
    try:
        for path,data in ((script,source.read_bytes()),(log,b""),(plist,plistlib.dumps(config))):
            exclusive_write(path,data)
            created.append(path)
    except Exception:
        for path in reversed(created):
            path.unlink()
        raise
    return plist

def main():
    if sys.platform != "darwin" or os.getuid() == 0:
        raise SystemExit("Run as the normal macOS user, without sudo")
    p=argparse.ArgumentParser()
    p.add_argument("--home",type=Path,default=Path.home()/"Library/Application Support/SalesFlowServerLab")
    p.add_argument("--core-port",type=int,default=47824)
    p.add_argument("--port",type=int,default=47823)
    p.add_argument("--tls-cert",type=Path)
    p.add_argument("--tls-key",type=Path)
    a=p.parse_args()
    plist=prepare(Path.home(),Path(sys.executable).absolute(),Path(__file__).with_name("gateway.py"),a.home.absolute(),a.core_port,a.port,
                  a.tls_cert.absolute() if a.tls_cert else None,a.tls_key.absolute() if a.tls_key else None)
    print("Prepared:",plist)
    print("Not started. See README for launchctl commands.")

if __name__=="__main__":
    main()
