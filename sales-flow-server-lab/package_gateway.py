"""Package only approved source files; never include a profile or credentials."""
import argparse, hashlib, zipfile
from pathlib import Path

FILES=("gateway.py","preflight.py","prepare_launch_agent.py","README.md","REMOTE_DEPLOYMENT.md","INSTALL_LAB.md")
NAME="SalesFlow-ServerLab-Gateway.zip"

def package(source,output):
    output.mkdir(parents=True,exist_ok=True)
    target=output/NAME
    with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name in FILES:
            path=source/name
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"Missing regular package file: {name}")
            info=zipfile.ZipInfo("SalesFlow-ServerLab-Gateway/"+name,date_time=(2026,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o100644 << 16
            z.writestr(info,path.read_bytes())
    with zipfile.ZipFile(target) as z:
        if z.testzip() is not None or z.namelist()!=["SalesFlow-ServerLab-Gateway/"+x for x in FILES]:
            raise RuntimeError("Archive verification failed")
    digest=hashlib.sha256(target.read_bytes()).hexdigest()
    (output/(NAME+".sha256")).write_text(f"{digest}  {NAME}\n")
    return target

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    a=p.parse_args()
    print(package(Path(__file__).resolve().parent,a.output))
