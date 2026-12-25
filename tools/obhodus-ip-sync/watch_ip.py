#!/usr/bin/env python3
"""Event-driven IPv4 change trigger; timer remains fallback. Does not update DNS directly."""
import os, selectors, subprocess, sys, time
from ip_sync import local_ip, Problem

def reconcile(previous,discover=local_ip,trigger=None):
    if trigger is None:
        trigger=lambda: subprocess.run(("systemctl","start","--no-block","obhodus-ip-sync.service"),capture_output=True,timeout=8,check=True)
    try: current=discover()
    except Problem:return previous
    if current==previous:return previous
    try:trigger()
    except (OSError,ValueError,subprocess.SubprocessError):return previous
    print("IPv4 changed or watcher started — DNS sync requested",flush=True)
    return current

def watch():
    # Subscribe before the first check, eliminating the observation gap.
    p=subprocess.Popen(("ip","-4","monitor","address","route"),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    try:
        assert p.stdout is not None
        os.set_blocking(p.stdout.fileno(),False)
        with selectors.DefaultSelector() as selector:
            selector.register(p.stdout,selectors.EVENT_READ)
            last=reconcile(None); first=deadline=None
            while True:
                now=time.monotonic()
                timeout=None if deadline is None else max(0,deadline-now)
                events=selector.select(timeout)
                if events:
                    data=os.read(p.stdout.fileno(),65536)
                    if not data:raise RuntimeError("IP monitor stopped")
                    now=time.monotonic()
                    first=now if first is None else first
                    deadline=min(now+2,first+10)
                if deadline is not None and time.monotonic()>=deadline:
                    last=reconcile(last)
                    first=deadline=None
    finally:
        if p.poll() is None:p.terminate()
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
if __name__=="__main__":
    try: watch()
    except (OSError,RuntimeError,subprocess.SubprocessError):
        print("Network watcher stopped; timer remains active",file=sys.stderr)
        sys.exit(1)
