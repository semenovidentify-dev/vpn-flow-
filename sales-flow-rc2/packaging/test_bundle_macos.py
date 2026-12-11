"""Run only on a fresh macOS CI account: actual LaunchServices and launchd smoke test.
No Telegram credentials, no live messages. Fail closed if data already exists."""
import json
import stat
import socket
import http.client
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

APP = pathlib.Path(sys.argv[1]).resolve()
HOME = pathlib.Path.home() / 'Library/Application Support/SalesFlowServerLab'
LABEL = f'gui/{os.getuid()}/app.salesflow.serverlab.daemon'
PORT = 47824
BASE = f'http://127.0.0.1:{PORT}'

def launchctl(*args, check=True):
    return subprocess.run(['launchctl', *args], check=check, capture_output=True, text=True)

def request(path, *, token=None, body=None):
    headers = {'Cookie': f'sf_token={token}'} if token else {}
    if body is not None:
        headers['Content-Type'] = 'application/json'
        body = json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=2) as r:
        return r.status, r.read()

def wait_for(fn, message, timeout=60):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            value = fn()
            if value:
                return value
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(0.5)
    raise RuntimeError(message)

def state():
    token = json.loads((HOME / 'secrets.json').read_text())['web_token']
    status, data = request('/api/state', token=token)
    return (token, json.loads(data)) if status == 200 else None

def stopped():
    try:
        request('/api/state')
    except urllib.error.HTTPError:
        return False
    except OSError:
        return True
    return False

def check_state(s):
    assert s['version'] == '0.6.0-server-lab.11', s
    assert s['mode'] == 'approve' and not s['running'], s
    assert not s['setup']['telegram'] and not s['bot']['has_token'], s

def open_app():
    subprocess.run(['/usr/bin/open', '-n', str(APP)], check=True)
    token, s = wait_for(state, 'LaunchServices did not start the Sales Flow service')
    check_state(s)
    ipc = HOME / "remote.sock"
    assert stat.S_ISSOCK(ipc.lstat().st_mode) and ipc.stat().st_mode & 0o777 == 0o600
    class LocalIPC(http.client.HTTPConnection):
        def connect(self):
            self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.sock.settimeout(3)
            self.sock.connect(str(ipc))
    conn = LocalIPC("127.0.0.1", PORT, timeout=3)
    try:
        conn.request("GET", "/api/state", headers={"Cookie": f"sf_token={token}"})
        result = conn.getresponse()
        assert result.status == 200
        check_state(json.loads(result.read()))
    finally:
        conn.close()
    assert launchctl('print', LABEL).returncode == 0
    assert request('/', token=token)[0] == 200
    assert request('/static/app.js', token=token)[0] == 200
    try:
        request('/api/state')
    except urllib.error.HTTPError as e:
        assert e.code == 403
    else:
        raise AssertionError('state exposed without token')
    print('LaunchServices + launchd + authenticated UI: OK', flush=True)
    return token

if not os.environ.get('GITHUB_ACTIONS') or HOME.exists() or launchctl('print', LABEL, check=False).returncode == 0 or not stopped():
    raise RuntimeError('Smoke test requires a fresh CI runner without Sales Flow or a listener on port 47824')
try:
    token = open_app()
    assert request('/api/quit', token=token, body={})[0] == 200
    wait_for(stopped, 'Service did not stop')
    wait_for(lambda: not (HOME / 'remote.sock').exists(), 'IPC socket was not removed')
    time.sleep(12)  # KeepAlive crash-restart throttle is 10s; prove clean exit stays stopped.
    assert stopped(), 'launchd restarted a cleanly stopped service'
    print('Clean stop / no automatic resurrection: OK', flush=True)
    open_app()
    print('Reopen after stop: OK', flush=True)
finally:
    if HOME.exists():
        log = HOME / 'logs/salesflow.log'
        if log.exists():
            print(log.read_text(errors='replace')[-6000:])
    launchctl('bootout', LABEL, check=False)
    shutil.rmtree(HOME, ignore_errors=True)
