#!/usr/bin/env python3
"""CI-only integration check; never point this at a real VPN service."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

import manager as m
import activate_core as ac

def configure():
    root=pathlib.Path(__file__).resolve().parent
    if not root.name.startswith('obhodus-ci-') or root.parent!=pathlib.Path('/var/tmp'):
        raise RuntimeError('Isolated CI directory required')
    prefix=root.name
    m.STATE=root/'state'
    m.BIN=root/'dummy-core'
    m.SERVICE=prefix+'.service'
    ac.SCRIPT=root/'check_systemd_rollback.py'
    ac.TIMER=prefix+'-rollback.timer'
    ac.SERVICE=prefix+'-rollback.service'
    return root

def run(*args):
    subprocess.run(args,check=True,timeout=30)

def exercise():
    root=configure()
    m.STATE.mkdir(mode=0o700)
    folder=m.STATE/'core-staging'/'core-ci'
    folder.mkdir(parents=True,mode=0o700)
    folder.parent.chmod(0o700)
    # Use two purpose-built ELF fixtures, not a renamed distro utility
    # (which may dispatch by argv[0], e.g. a multicall coreutils binary).
    source=root/'dummy.c'
    source.write_text('#include <unistd.h>\n#include <stdio.h>\n#ifndef BUILD_ID\n#define BUILD_ID 0\n#endif\nint main(void) { printf("fixture %d\\n", BUILD_ID); fflush(stdout); for (;;) sleep(1); }\n')
    for build,name in ((1,'previous'),(2,'candidate')):
        run('cc','-O2','-DBUILD_ID='+str(build),str(source),'-o',str(folder/name))
    shutil.copy2(folder/'previous',m.BIN)
    old=ac.sha256_file(folder/'previous')
    new=ac.sha256_file(folder/'candidate')
    keys=m.STATE/'keys.txt'
    keys.write_text('current access state, must survive rollback')
    unit=ac.UNITS/m.SERVICE
    unit.write_text('[Unit]\nDescription=Isolated CI dummy core\n[Service]\nType=exec\nExecStart='+str(m.BIN)+'\n')
    try:
        run('systemctl','daemon-reload')
        run('systemctl','start',m.SERVICE)
        deadline=int(time.time())+20
        ac.arm(deadline)
        trial={'folder':folder.name,'deadline':deadline,'previous_sha256':old,'candidate_sha256':new}
        m.atomic(ac.marker(),json.dumps(trial))
        ac.replace_binary(folder/'candidate',new)
        run('systemctl','restart',m.SERVICE)
        assert ac.sha256_file(m.BIN)==new
        if not m.active(m.SERVICE): raise AssertionError('Candidate fixture failed to stay active')
        # No manual rollback call: systemd must launch the actual recovery
        # script as a separate process even after this test's activation returns.
        end=time.monotonic()+70
        while time.monotonic()<end:
            if not ac.marker().exists() and ac.sha256_file(m.BIN)==old and m.active(m.SERVICE):
                break
            time.sleep(1)
        else:
            subprocess.run(['journalctl','-u',ac.SERVICE,'--no-pager','-n','40'],check=False)
            raise AssertionError('Real timer did not restore old binary')
        assert keys.read_text()=='current access state, must survive rollback'
        assert (m.STATE/'attached').read_text().strip()==old
        assert m.apply_record()['status']=='pending'
        print('SYSTEMD ROLLBACK PASS: binary restored; current keys unchanged',flush=True)
    except Exception:
        for name in (m.SERVICE,ac.TIMER,ac.SERVICE):
            subprocess.run(['systemctl','status',name,'--no-pager'],check=False)
            subprocess.run(['journalctl','-u',name,'--no-pager','-n','30'],check=False)
        raise
    finally:
        subprocess.run(['systemctl','disable','--now',ac.TIMER],check=False)
        subprocess.run(['systemctl','stop',ac.SERVICE,m.SERVICE],check=False)
        for name in (m.SERVICE,ac.TIMER,ac.SERVICE):
            (ac.UNITS/name).unlink(missing_ok=True)
        subprocess.run(['systemctl','daemon-reload'],check=False)

def main():
    if os.geteuid()!=0 or os.environ.get('GITHUB_ACTIONS')!='true':
        raise SystemExit('Root on GitHub Actions only')
    if pathlib.Path('/proc/1/comm').read_text().strip()!='systemd':
        raise SystemExit('Real systemd required')
    with tempfile.TemporaryDirectory(prefix='obhodus-ci-',dir='/var/tmp') as d:
        root=pathlib.Path(d)
        for name in ('manager.py','activate_core.py','stage_core.py','check_systemd_rollback.py'):
            shutil.copyfile(pathlib.Path(__file__).with_name(name),root/name)
        subprocess.run([sys.executable,str(root/'check_systemd_rollback.py'),'exercise'],check=True,timeout=160)

if __name__=='__main__':
    if len(sys.argv)==2 and sys.argv[1]=='rollback':
        configure()
        ac.rollback()
    elif len(sys.argv)==2 and sys.argv[1]=='exercise':
        configure()
        exercise()
    else:
        main()
