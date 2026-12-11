"""Read-only, redacted local diagnostics. No network except the private core IPC."""
import argparse, json, os, platform, re, stat, sys
from pathlib import Path
from gateway import upstream_private, safe_state, tls_context

def private(path, kind):
    try:
        s=path.lstat()
        predicate={"directory":stat.S_ISDIR,"file":stat.S_ISREG,"socket":stat.S_ISSOCK}[kind]
        if not predicate(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
            return "unsafe"
        return "ok"
    except FileNotFoundError:
        return "missing"
    except OSError:
        return "unavailable"

def inspect(home, token_file, port, cert=None, key=None, call=upstream_private):
    checks={}
    checks["profile"]=private(home,"directory")
    checks["socket_path_length"]="ok" if len(os.fsencode(str(home/"remote.sock")))<=103 else "too_long_for_macos"
    checks["ipc"]=private(home/"remote.sock","socket") if checks["profile"]=="ok" else "not_checked"
    checks["core_credentials"]=private(home/"secrets.json","file") if checks["profile"]=="ok" else "not_checked"
    checks["pairing_directory"]=private(token_file.parent,"directory")
    checks["pairing_token"]=private(token_file,"file") if checks["pairing_directory"]=="ok" else "not_checked"
    if checks["pairing_token"]=="ok":
        try:
            if token_file.stat().st_size>128 or not re.fullmatch(r"[A-Za-z0-9_-]{43,100}",token_file.read_text().strip()):
                checks["pairing_token"]="invalid"
        except (OSError,UnicodeError):
            checks["pairing_token"]="unavailable"
    checks["tls"]="not_configured"
    if cert is not None or key is not None:
        try:
            tls_context(cert,key)
            checks["tls"]="loaded_not_externally_verified"
        except Exception:
            checks["tls"]="invalid"
    state=None
    checks["core"]="not_checked"
    if all(checks[k]=="ok" for k in ("profile","ipc","core_credentials","socket_path_length")):
        try:
            raw=call(home,port,"/api/state")
            if type(raw.get("running")) is not bool or not isinstance(raw.get("counts"),dict):
                raise ValueError("invalid state")
            state=safe_state(raw)
            checks["core"]="ok"
        except Exception:
            checks["core"]="unavailable"
    return {"schema":1,"platform":platform.system(),"architecture":platform.machine(),
            "checks":checks,"core_state":state,"external_route":"not_tested",
            "telegram_live_delivery":"not_tested"}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--home",type=Path,default=Path.home()/"Library/Application Support/SalesFlowServerLab")
    p.add_argument("--token-file",type=Path,default=Path.home()/".salesflow-remote/token")
    p.add_argument("--core-port",type=int,default=47824)
    p.add_argument("--tls-cert",type=Path)
    p.add_argument("--tls-key",type=Path)
    a=p.parse_args()
    if not 1024<=a.core_port<=65535:p.error("invalid core port")
    result=inspect(a.home,a.token_file,a.core_port,a.tls_cert,a.tls_key)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    checks=result["checks"]
    return 0 if all(checks[k]=="ok" for k in ("profile","ipc","core_credentials","pairing_directory","pairing_token","socket_path_length","core")) and checks["tls"]!="invalid" else 1

if __name__=="__main__":
    sys.exit(main())
