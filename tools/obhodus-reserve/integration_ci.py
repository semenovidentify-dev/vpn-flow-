"""Throwaway hosted Ubuntu runner only. Stand-in for the actual network."""
import json
import os
from pathlib import Path
import tempfile
import time
import subprocess
import sys
import reserve as r
from test_reserve import KT, DION, ring, mts

def configs(out):
    for p, room in [('ktalk', KT), ('dion', DION)]:
        obj = r.render(p, room, mts(), r.parse_ring(ring('a' * 64)))
        (out / (p + '.json')).write_text(json.dumps(obj))

def system_test():
    assert os.geteuid() == 0 and os.environ.get('GITHUB_ACTIONS') == 'true'
    assert not any(path.exists() for path in (r.MTS.parent, r.STATE, r.HOME))
    assert all(not (r.UNITS/r.service(p)).exists() for p in r.PORTS)
    assert not (r.UNITS/r.MAIN).exists()
    with tempfile.TemporaryDirectory() as d:
        # A harmless local HTTP stub that refuses root privileges. Reports
        # only a fixture generation counter and its PID, never credentials.
        stub = b"""#!/usr/bin/python3 -I
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import json, os, sys
assert os.geteuid() != 0 and os.getegid() != 0
obj = json.loads(Path(sys.argv[1]).read_text())
assert len(obj['crypto']['keys']) == 1
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({'link':'up','keys':{},'pid':os.getpid()}).encode())
HTTPServer(('127.0.0.1', int(obj['stats']['listen'].split(':')[1])), Handler).serve_forever()
"""
        src = Path('reserve.py').read_text()
        # The local stub replaces only the expected binary digest and file path.
        src = src.replace(r.HASHES[r.cpu()], r.digest(stub))
        script = Path(d)/'reserve.py'
        script.write_text(src)
        for path in (r.MTS.parent, r.STATE, Path('/opt/ghostlane-rtc')):
            path.mkdir(mode=0o755)
        r.write(r.RING, ring('a' * 64))
        r.write(r.MTS, json.dumps(mts()).encode())
        r.write(Path('/opt/ghostlane-rtc/olcrtc'), stub, 0o755)
        main = r.UNITS/r.MAIN
        r.write(main, b'[Service]\nType=simple\nExecStart=/usr/bin/sleep 600\n', 0o644)
        r.ctl('daemon-reload')
        r.ctl('start',r.MAIN)
        def run(*args, input=None):
            subprocess.run([r.RUN, '-I', str(script), *args], input=input, text=True, timeout=160, check=True)
        def pid():
            import urllib.request
            with urllib.request.urlopen('http://127.0.0.1:19465/stats',timeout=1) as resp:
                return json.load(resp)['pid']
        try:
            run(input=KT+'\n')
            assert r.link('ktalk') == 'up'
            leader = pid()
            r.write(r.RING, ring('b' * 64))
            time.sleep(2)
            assert pid() != leader and r.active(r.MAIN)
            print('PASS: service start, unprivileged user, sealed config, key rotation', flush=True)
            r.write(r.RING, b'')
            time.sleep(2)
            assert r.link('ktalk') != 'up' and r.active(r.MAIN)
            print('PASS: invalid ring shuts down the reserve only', flush=True)
            r.write(r.RING, ring('b' * 64))
            run('remove', 'ktalk')
            assert not r.active(r.service('ktalk')) and r.active(r.MAIN)
            assert not r.conf('ktalk').exists()
            print('PASS: remove leaves main service active')
        finally:
            for name in (r.service('ktalk'),r.MAIN):
                r.ctl('stop',name,check=False)
                (r.UNITS/name).unlink(missing_ok=True)
            r.ctl('daemon-reload')

if __name__ == '__main__':
    if len(sys.argv) > 1:
        configs(Path(sys.argv[1]))
    else:
        system_test()
