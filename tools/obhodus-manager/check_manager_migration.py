#!/usr/bin/env python3
"""Exercise actual 1.3.16 -> 1.3.17 Manager HTTP entrypoint and deploy/rollback.

Only fixture paths/ports and the systemctl boundary are substituted. Both
Manager processes, HTTP authentication, templates, SQLite and deploy shell
script are real. No system service, production key or room is accessed.
"""
import base64, hashlib, http.client, json, os, shutil, socket, subprocess
import sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

OLD_SHA='6869263e8ed861316ca99ed68664905eb3d0a1f4'
INV='a'*32
KIN='b'*32
OWNER='a'*64
GUEST='b'*64
ROOM='https://fixture.ktalk.ru/test-room'
PASSWORD='fixture-manager-only'

def sha(b): return hashlib.sha256(b).hexdigest()
def kid(key): return sha(bytes.fromhex(key))[:16]
def port():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        return s.getsockname()[1]

def stats_server(data):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a): pass
        def do_GET(self):
            self.send_response(200)
            self.send_header('Content-Type','application/json')
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())
    srv=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    return srv

BOOTSTRAP=r'''
import os,sys
from pathlib import Path
sys.path.insert(0,os.environ['FIX_APP'])
import manager as m
m.STATE=Path(os.environ['FIX_STATE']); m.RING=m.STATE/'keys.txt'
m.APP=Path(os.environ['FIX_APP'])/'manager.py'
m.CONFIG=Path(os.environ['FIX_CONFIG']); m.BIN=Path(sys.executable)
m.PORT=int(os.environ['FIX_PORT'])
m.STATS_URL=os.environ['FIX_MTS_STATS']
if hasattr(m,'KTALK_ROOM'):
    m.KTALK_ROOM=Path(os.environ['FIX_ROOM'])
    m.KTALK_STATS=os.environ['FIX_KTALK_STATS']
m.serve()
'''
SYSTEMCTL=r'''
#!/usr/bin/env python3
import os,signal,subprocess,sys,time
from pathlib import Path
root=Path(os.environ['FIX_ROOT'])
pidfile=root/'manager.pid'
args=sys.argv[1:]
with (root/'systemctl.log').open('a') as log: print(' '.join(args),file=log)
def running():
    if not pidfile.exists(): return False
    try:
        p=int(pidfile.read_text())
        data=Path('/proc/'+str(p)+'/stat').read_text()
        return data.split(') ',1)[1][0]!='Z'
    except (OSError,ValueError,IndexError): return False
def stop():
    if running():
        os.kill(int(pidfile.read_text()),signal.SIGTERM)
        for _ in range(100):
            if not running(): break
            time.sleep(.025)
        else: raise SystemExit(4)
    pidfile.unlink(missing_ok=True)
def start():
    if running(): return
    with (root/'manager.log').open('ab') as log:
        proc=subprocess.Popen([sys.executable,str(root/'bootstrap.py')],stdout=log,stderr=log,start_new_session=True)
    pidfile.write_text(str(proc.pid))
if args[:1]==['is-active']:
    service=args[-1]
    raise SystemExit(0 if service in ('ghostlane-mts.service','obhodus-reserve-ktalk.service') or service=='obhodus-manager.service' and running() else 3)
if args[:1]==['show']:
    service=args[1]
    pid=os.environ['FIX_CORE_PID'] if service=='ghostlane-mts.service' else os.environ['FIX_KTALK_PID']
    inv=os.environ['FIX_MTS_INV'] if service=='ghostlane-mts.service' else os.environ['FIX_KTALK_INV']
    if '--value' in args: print(inv if 'InvocationID' in args else pid)
    else: print('MainPID='+pid+'\nInvocationID='+inv)
    raise SystemExit(0)
if args[:1] in (['start'],['stop'],['restart']) and args[1]=='obhodus-manager.service':
    if args[0] in ('stop','restart'): stop()
    if args[0] in ('start','restart'): start()
    raise SystemExit(0)
raise SystemExit(5)
'''.lstrip()

def request(port,path='/',auth=True):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=4)
    try:
        headers={'Host':'127.0.0.1:8790'}
        if auth: headers['Authorization']='Basic '+base64.b64encode(('admin:'+PASSWORD).encode()).decode()
        c.request('GET',path,headers=headers)
        r=c.getresponse()
        return r.status,r.read().decode()
    finally: c.close()

def await_page(p,want):
    for _ in range(40):
        try:
            status,page=request(p)
            if status==200 and want in page: return page
        except (OSError,ValueError): pass
        time.sleep(.25)
    raise AssertionError('Expected manager version did not answer')

def run(old,new,rollback=False):
    with tempfile.TemporaryDirectory(prefix='manager-migration-') as name:
        root=Path(name); app=root/'app'; state=root/'state'; source=root/'source'; fake=root/'bin'
        for p in (app,state,fake): p.mkdir()
        shutil.copytree(new,source)
        for f in ('manager.py','stage_core.py','activate_core.py','telegram_alerts.py'):
            shutil.copyfile(old/f,app/f)
        room=root/'ktalk.room'; room.write_text(ROOM+'\n'); room.chmod(0o600)
        # Reproduce the actual VPS failure condition: the candidate source
        # sees a configured ambient KTalk room during its deploy self-tests.
        candidate=source/'manager.py'
        original=candidate.read_text()
        anchor="KTALK_ROOM=Path('/opt/obhodus-reserve338/ktalk.room')"
        assert original.count(anchor)==1
        candidate.write_text(original.replace(anchor,"KTALK_ROOM=Path("+repr(str(room))+")"))
        cfg=root/'mts.yaml'; cfg.write_text('crypto:\n  keys_file: /var/lib/obhodus-manager/keys.txt\n')
        core=subprocess.Popen([sys.executable,'-c','import time; time.sleep(120)',str(cfg)])
        ktalk=subprocess.Popen([sys.executable,'-c','import time; time.sleep(120)',str(room)])
        mts_stats=stats_server({'link':'up','keys':{},'total':{'up':0,'down':0},'sessions':{}})
        ktalk_stats=stats_server({'link':'up','keys':{},'total':{'up':0,'down':0},'sessions':{kid(GUEST):1},'ring_key_ids':[kid(OWNER),kid(GUEST)]})
        p=port()
        env=dict(os.environ,PATH=str(fake)+':'+os.environ['PATH'],FIX_ROOT=str(root),FIX_APP=str(app),
                 FIX_STATE=str(state),FIX_CONFIG=str(cfg),FIX_ROOM=str(room),FIX_PORT=str(p),
                 FIX_CORE_PID=str(core.pid),FIX_KTALK_PID=str(ktalk.pid),FIX_MTS_INV=INV,FIX_KTALK_INV=KIN,
                 FIX_MTS_STATS='http://127.0.0.1:'+str(mts_stats.server_port)+'/stats',
                 FIX_KTALK_STATS='http://127.0.0.1:'+str(ktalk_stats.server_port)+'/stats')
        doc={'prefix':'olcrtc://mtslink?vp8channel@https://my.mts-link.ru/j/123/456#','suffix':'$LTE-MTS-Permanent','users':[
            {'id':'1'*32,'name':'Owner','key':OWNER,'owner':True,'active':True},
            {'id':'2'*32,'name':'Guest','key':GUEST,'owner':False,'active':True}]}
        ring=('# obhodus-manager/v2\n# '+json.dumps(doc,separators=(',',':'))+'\n'+OWNER+'\n'+GUEST+'\n').encode()
        originals={'keys.txt':ring,'password':(PASSWORD+'\n').encode(),'attached':sha(Path(sys.executable).read_bytes()).encode(),
                   'apply.json':json.dumps({'status':'confirmed','digest':sha(ring),'identity':{'pid':str(core.pid),'invocation':INV},'result':{'count':2,'closed':0}}).encode(),
                   'vps-billing.json':json.dumps({'service':'123456','due':'2027-01-02','amount':'560'}).encode()}
        for f,b in originals.items():
            (state/f).write_bytes(b); (state/f).chmod(0o600)
        # Existing usage for BOTH independent carriers must survive update and rollback.
        import sqlite3,datetime
        day=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        histories={'traffic.sqlite3':(111,222),'ktalk-traffic.sqlite3':(55,22)}
        for filename,(up,down) in histories.items():
            with sqlite3.connect(state/filename) as db:
                db.execute('CREATE TABLE daily (day TEXT NOT NULL,kid TEXT NOT NULL,up INTEGER NOT NULL,down INTEGER NOT NULL,PRIMARY KEY(day,kid))')
                db.execute('CREATE TABLE coverage (day TEXT PRIMARY KEY,samples INTEGER NOT NULL,gaps INTEGER NOT NULL)')
                db.execute('CREATE TABLE baseline (id INTEGER PRIMARY KEY CHECK(id=1), stamp INTEGER NOT NULL, epoch TEXT NOT NULL, counters TEXT NOT NULL)')
                db.execute('CREATE TABLE recent_activity (kid TEXT PRIMARY KEY,stamp INTEGER NOT NULL)')
                db.execute('INSERT INTO daily VALUES(?,?,?,?)',(day,kid(GUEST),up,down))
                db.execute('INSERT INTO coverage VALUES(?,?,?)',(day,1,0))
        (root/'bootstrap.py').write_text(BOOTSTRAP)
        (fake/'systemctl').write_text(SYSTEMCTL); (fake/'systemctl').chmod(0o755)
        script=(source/'deploy_manager.sh').read_text()
        for a,b in (('APP=/opt/obhodus-manager','APP='+str(app)),('STATE=/var/lib/obhodus-manager','STATE='+str(state)),
                    ('/root/obhodus-manager-backup.',str(root/'backup.')),('[[ $EUID -eq 0 ]]','true'),
                    ("Path('/var/lib/obhodus-manager/password')","Path("+repr(str(state/'password'))+")"),
                    ("http://127.0.0.1:8790/","http://127.0.0.1:"+str(p)+"/")):
            assert a in script,a
            script=script.replace(a,b)
        # Keep the real health request's Host matching the exact production allowance.
        script=script.replace("headers={'Authorization':'Basic '+token}","headers={'Authorization':'Basic '+token,'Host':'127.0.0.1:8790'}")
        if rollback:
            script=script.replace('Manager 1.3.17 · МТС / Толк','fixture intentional health mismatch')
        (source/'deploy_manager.sh').write_text(script)
        def ctl(*args): return subprocess.run(['systemctl',*args],env=env,check=True)
        try:
            ctl('start','obhodus-manager.service')
            before=await_page(p,'Manager 1.3.16 · МТС / Толк')
            assert GUEST not in before and ROOM not in before
            assert before.count('aria-label="Копировать ключ"')==2
            assert 'class="home-traffic"' in before
            assert '<header>' not in before and 'id="dock"' in before
            assert before.count('class="carrier-stat"')==2 and before.count('class="shared-day-row"')==7 and 'data-chart-selected="mts"' in before and '<summary>О трафике VPS</summary>' not in before
            assert '333 Б' in before and '77 Б' in before
            assert OWNER not in before and request(p,auth=False)[0]==401
            result=subprocess.run(['bash',str(source/'deploy_manager.sh')],env=env,capture_output=True,text=True,timeout=90)
            if rollback:
                assert result.returncode!=0,'Unexpected success'
                after=await_page(p,'Manager 1.3.16 · МТС / Толк')
                assert 'Manager deployment failed; restoring previous files' in result.stderr
                assert (app/'manager.py').read_bytes()==(old/'manager.py').read_bytes()
            else:
                assert result.returncode==0,result.stdout[-3000:]+result.stderr[-3000:]
                assert 'MANAGER READY' in result.stdout
                after=await_page(p,'Manager 1.3.17 · МТС / Толк')
                assert GUEST not in after and ROOM not in after
                assert after.count('aria-label="Копировать ключ"')==2
                assert 'aria-label="Создать ключ"' in after
                assert 'class="home-traffic"' in after and 'class="today-card"' not in after
                assert 'data-live="hist1">333 Б' in after and 'data-live="ktalk_hist1">77 Б' in after
                assert 'data-live="bundle_sync"' in after
                assert 'data-live="ktalk_sync_short"' not in after
                data=json.loads(request(p,'/?view=snapshot')[1])['live']
                assert data['transports'][kid(GUEST)]=='Онлайн · Толк'
                assert data['values']['ktalk_sync']=='Ключи синхронизированы'
                h=json.loads(request(p,'/?view=history')[1])
                assert h['values']['hist1']=='333 Б' and h['values']['ktalk_hist1']=='77 Б'
                assert all(x not in json.dumps(data) for x in (ROOM,OWNER,GUEST))
            assert GUEST not in after and ROOM not in after
            assert after.count('aria-label="Копировать ключ"')==2
            if rollback: assert after.count('class="carrier-stat"')==2 and after.count('class="shared-day-row"')==7 and 'data-chart-selected="mts"' in after and '<summary>О трафике VPS</summary>' not in after and 'id="dock"' in after
            else:
                assert 'Всего — с запуска ядра' not in after
                assert 'data-carrier-state="mtslink"' in after and 'data-carrier-state="ktalk"' in after
                assert 'Доступен' in after
                assert '<header>' not in after and 'id="theme-toggle"' not in after
                assert '<html lang="ru" data-theme="light">' in after
                assert 'id="dock"' in after and 'class="manager-nav"' in after
                assert 'aria-label="Главная"' in after
                assert after.count('class="carrier-stat"')==2
                assert after.count('class="shared-history"')==1 and after.count('class="shared-day-row"')==7
                assert 'data-chart-selected="mts"' in after and 'data-chart-selected="ktalk"' in after
                assert '<summary>О трафике VPS</summary>' not in after
                assert '<details class="sync-explain"><summary>Подробнее</summary>' not in after
                assert 'safe-area-max-inset-bottom' in after
                assert '/* CONTENT_SWIPE_START */' in after and 'home-pull-feedback' not in after and 'overscroll-behavior-y:auto' in after
                assert '--primary:#D7FF3E' in after and '--nav-active:#ECECEC' in after
            assert OWNER not in after and request(p,auth=False)[0]==401
            for f,b in originals.items(): assert (state/f).read_bytes()==b,f
            h=json.loads(request(p,'/?view=history')[1])
            assert h['values']['hist1']=='333 Б' and h['values']['ktalk_hist1']=='77 Б'
            for filename,expected in histories.items():
                with sqlite3.connect(state/filename) as db:
                    assert db.execute('SELECT up,down FROM daily WHERE day=? AND kid=?',(day,kid(GUEST))).fetchone()==expected
            assert core.poll() is None and ktalk.poll() is None
            calls=(root/'systemctl.log').read_text().splitlines()
            assert not any(x.startswith(('stop ghostlane-mts','restart ghostlane-mts','stop obhodus-reserve','restart obhodus-reserve')) for x in calls)
            print('MANAGER REAL HTTP MIGRATION '+('ROLLBACK PASS' if rollback else 'UPGRADE PASS'))
        finally:
            subprocess.run(['systemctl','stop','obhodus-manager.service'],env=env,check=False)
            for proc in (core,ktalk):
                proc.terminate(); proc.wait(timeout=5)
            for srv in (mts_stats,ktalk_stats): srv.shutdown(); srv.server_close()

if __name__=='__main__':
    old=Path(sys.argv[1]).resolve(); new=Path(__file__).resolve().parent
    assert 'Manager 1.3.16' in (old/'manager.py').read_text()
    run(old,new); run(old,new,rollback=True)
