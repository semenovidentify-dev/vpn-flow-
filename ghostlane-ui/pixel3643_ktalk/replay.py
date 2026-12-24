#!/usr/bin/env python3
from pathlib import Path
import subprocess
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"pixel3643_dns"))
from expand import expand
from prepare_move_payload import apply
assert len(sys.argv)==2 and not sys.flags.optimize
root=expand("342",Path(sys.argv[1]).resolve())
apply(root)
subprocess.run(["git","diff","--check"],cwd=root,check=True)
