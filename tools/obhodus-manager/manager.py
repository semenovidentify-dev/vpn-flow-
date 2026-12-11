#!/usr/bin/env python3
"""Obhodus Manager 0.3: acknowledged key-ring reload, protected owner."""
import base64, getpass, hashlib, hmac, html, json, os, re, secrets, shutil, subprocess, sys, tempfile, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

STATE=Path('/var/lib/obhodus-manager')
APP=Path('/opt/obhodus-manager/manager.py')
UNIT=Path('/etc/systemd/system/obhodus-manager.service')
CONFIG=Path('/etc/ghostlane-rtc/mts.yaml')
BIN=Path('/opt/ghostlane-rtc/olcrtc')
RING=STATE/'keys.txt'
SERVICE='ghostlane-mts.service'
PORT=8790
LOCK=threading.RLock()
KEY=re.compile(r'[0-9a-f]{64}\Z')
def cmd(*args):
    return subprocess.run(args,capture_output=True,text=True,timeout=15)
def active(service):
    return cmd('systemctl','is-active',service).returncode==0
def read_config():
    return CONFIG.read_text(encoding='utf-8')
def ring_configured():
    try:
        # Deliberately narrow: only the explicitly provisioned absolute path,
        # no inline keys, no single-key directive.
        s=read_config()
        return (len(re.findall(r'(?m)^crypto:\s*$',s))==1 and
                len(re.findall(r'(?m)^  keys_file: /var/lib/obhodus-manager/keys\.txt\s*$',s))==1 and
                not re.search(r'(?m)^\s+(?:key|key_file|keys):',s))
    except OSError: return False
def diagnostic():
    result={'vpn_active':active(SERVICE),'old_manager_active':active('olcrtc-manager.service'),
            'config_exists':CONFIG.is_file(),'binary_exists':BIN.is_file(),
            'ring_configured':ring_configured()}
    if CONFIG.is_file():
        s=read_config()
        result['crypto_fields']=re.findall(r'(?m)^\s+(key|key_file|keys|keys_file):',s)
    if BIN.is_file():
        data=BIN.read_bytes()
        result['binary_mentions_keys_file']=b'keys_file' in data
        result['binary_mentions_SIGHUP']=b'SIGHUP' in data
        import hashlib
        result['binary_sha256']=hashlib.sha256(data).hexdigest()
    pid=cmd('systemctl','show',SERVICE,'-p','MainPID','--value').stdout.strip()
    result['main_pid']=pid if pid.isdigit() else 'unknown'
    try:
        args=Path('/proc/'+pid+'/cmdline').read_bytes().split(b'\0')
        result['expected_active_config']=str(CONFIG).encode() in args
        result['expected_active_binary']=Path('/proc/'+pid+'/exe').resolve()==BIN.resolve()
    except OSError:
        result['expected_active_config']=False
        result['expected_active_binary']=False
    return result
def atomic(path,text):
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.manager-')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            os.fchmod(f.fileno(),0o600); f.write(text); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
        d=os.open(path.parent,os.O_DIRECTORY)
        try: os.fsync(d)
        finally: os.close(d)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def split_uri(uri):
    if len(uri)>4096 or any(c.isspace() for c in uri): raise ValueError('Некорректная ссылка')
    m=re.fullmatch(r'(olcrtc://mtslink\?vp8channel(?:<[^<>]+>)?@[^#]+#)([0-9a-fA-F]{64})(\$.*)?',uri)
    if not m: raise ValueError('Нужна исходная ссылка MTS Link')
    return m[1],m[2].lower(),m[3] or ''
def load():
    # Key metadata are in comments of the same atomic file as active keys.
    lines=RING.read_text().splitlines()
    if not lines or lines[0]!='# obhodus-manager/v2': raise ValueError('Файл не подключён к панели')
    doc=json.loads(lines[1].removeprefix('# ')); users=doc['users']
    validate(doc)
    if lines[2:]!=[u['key'] for u in users if u['active']]: raise ValueError('Кольцо ключей изменено извне')
    return doc
def validate(doc):
    split_uri(doc['prefix']+'0'*64+doc['suffix'])
    users=doc['users']
    if not 1<=len(users)<=100: raise ValueError('Неверное количество профилей')
    if len({u['id'] for u in users})!=len(users) or len({u['key'] for u in users})!=len(users): raise ValueError('Дубликаты')
    owners=[u for u in users if u['owner']]
    if len(owners)!=1 or not owners[0]['active']: raise ValueError('Ключ владельца защищён')
    for u in users:
        if not KEY.fullmatch(u['key']) or not re.fullmatch('[a-f0-9]{32}',u['id']) or type(u['active'])!=bool or type(u['owner'])!=bool or not 1<=len(u['name'])<=80 or any(ord(c)<32 for c in u['name']): raise ValueError('Некорректный профиль')
def save(doc):
    validate(doc)
    atomic(RING,'# obhodus-manager/v2\n# '+json.dumps(doc,ensure_ascii=True,separators=(',',':'))+'\n'+''.join(u['key']+'\n' for u in doc['users'] if u['active']))
def ready():
    if not (STATE/'attached').is_file() or not ring_configured() or not active(SERVICE): return False
    try:
        # No writes if a different binary/config has been deployed since attachment.
        d=diagnostic()
        if not d['expected_active_config'] or not d['expected_active_binary'] or d['binary_sha256']!=(STATE/'attached').read_text().strip(): return False
        load(); return True
    except (OSError,ValueError,KeyError,TypeError): return False
def attach():
    if os.geteuid()!=0: raise SystemExit('Run as root')
    d=diagnostic()
    if not all(d.get(k) for k in ('vpn_active','ring_configured','expected_active_config','expected_active_binary','binary_mentions_keys_file','binary_mentions_SIGHUP')):
        raise SystemExit('STOP: проверка конфигурации не пройдена. Ничего не изменено.')
    if (STATE/'attached').exists(): raise SystemExit('Already attached')
    print('Только после независимой проверки поддержки горячей перезагрузки установленным ядром.')
    if input('Введите ATTACH для подтверждения: ')!='ATTACH': raise SystemExit('Cancelled')
    prefix,key,suffix=split_uri(getpass.getpass('Ваша действующая ссылка (не отображается): '))
    lines=[x.strip() for x in RING.read_text().splitlines() if x.strip() and not x.lstrip().startswith('#')]
    if len(lines)!=1 or lines[0].lower()!=key: raise SystemExit('STOP: исходный ключ не совпадает или в кольце есть другие ключи.')
    save({'prefix':prefix,'suffix':suffix,'users':[{'id':uuid.uuid4().hex,'name':'Владелец','key':key,'owner':True,'active':True}]})
    atomic(STATE/'attached',d['binary_sha256']+'\n')
    print('Подключено. Список активных ключей не изменён. Перезапуск не выполнялся.')
ACK_RE=re.compile(r'key ring reloaded: (\d+) keys? \(added (\d+), removed (\d+)\), closed (\d+) peers?
    with LOCK:
        if not ready(): raise ValueError('Интеграция не активирована')
        if action=='sync':
            resync(); return
        if not confirmed(): raise ValueError('Сначала подтвердите синхронизацию ядра')
        old=RING.read_text(); doc=load(); users=doc['users']
        before={u['key'] for u in users if u['active']}
        owner=next(u.copy() for u in users if u['owner'])
        if action=='create':
            users.append({'id':uuid.uuid4().hex,'name':name.strip(),'key':secrets.token_hex(32),'owner':False,'active':True})
        else:
            u=next((x for x in users if x['id']==uid and not x['owner']),None)
            if not u: raise ValueError('Профиль защищён или отсутствует')
            if action=='block': u['active']=False
            elif action=='enable': u['active']=True
            elif action=='rotate' and u['active']: u['key']=secrets.token_hex(32)
            elif action=='delete': users.remove(u)
            else: raise ValueError('Недопустимое действие')
        if owner!=next(x for x in users if x['owner']): raise ValueError('Ключ владельца изменён')
        validate(doc)
        after={u['key'] for u in users if u['active']}
        check=checkpoint() if before!=after else None
        atomic(STATE/'keys.backup',old)
        if check: record_pending()
        save(doc)
        if check: reload_confirm(check,len(after),(len(after-before),len(before-after)))
        else:
            # Metadata-only edits leave the active ring unchanged.
            rec=apply_record()
            rec['digest']=ring_digest()
            atomic(STATE/'apply.json',json.dumps(rec))
def page(csrf,message='',nonce=''):
    e=html.escape
    def button(uid,action,label):
        return '<form method="post"><input type="hidden" name="csrf" value="'+csrf+'"><input type="hidden" name="id" value="'+uid+'"><button name="action" value="'+action+'">'+label+'</button></form>'
    d=diagnostic()
    s='<h1>Обходус Manager</h1><p class="muted">0.3 · MTS Link / olcRTC</p>'
    s+='<section><b>VPN: '+('сервис запущен' if d['vpn_active'] else 'сервис не активен')+'</b><p>Старый менеджер: '+('запущен' if d['old_manager_active'] else 'не активен')+'</p></section>'
    if message: s+='<section>'+e(message)+'</section>'
    if not ready():
        s+='<section><h2>Подключение к VPN не активировано</h2><p>Панель установлена на VPS. Действующие настройки не менялись. Управление пользователями откроется после безопасной миграции и проверки ядра.</p><pre>'+e(json.dumps(d,ensure_ascii=False,indent=2))+'</pre></section>'
    else:
        doc=load()
        ok=confirmed()
        rec=apply_record()
        total=len(doc['users']); enabled=sum(u['active'] for u in doc['users'])
        s+='<div class="metrics"><section><small>Профили</small><h2>'+str(total)+'</h2></section><section><small>Разрешён доступ</small><h2>'+str(enabled)+'</h2></section></div>'
        s+='<section><h2>Синхронизация ядра</h2><p class="'+('good' if ok else 'warn')+'">'+('Подтверждена журналом olcRTC' if ok else 'Не подтверждена · изменения приостановлены')+'</p>'
        if ok:
            res=rec['result']; s+='<p>Ключей: '+str(res['count'])+' · закрыто сессий при последнем обновлении: '+str(res['closed'])+'</p>'
        s+=button('','sync','Синхронизировать ключи')+'</section>'
        if ok: s+='<section><h2>Пользователи</h2><form method="post"><input type="hidden" name="csrf" value="'+csrf+'"><input name="name" maxlength="80" required placeholder="Имя пользователя"><button name="action" value="create">Добавить</button></form></section>'
        for u in doc['users']:
            s+='<section><b>'+e(u['name'])+'</b><p>'+('Владелец · защищён' if u['owner'] else 'Разрешён' if u['active'] else 'Заблокирован')+'</p>'
            if not u['owner'] and ok:
                s+='<div class="actions">'+button(u['id'],'block' if u['active'] else 'enable','Заблокировать' if u['active'] else 'Разблокировать')
                if u['active']: s+=button(u['id'],'rotate','Новый ключ')
                s+=button(u['id'],'delete','Удалить')+'</div>'
                if u['active']: s+='<details><summary>Ссылка для подключения</summary><input class="link" readonly value="'+e(doc['prefix']+u['key']+doc['suffix'],quote=True)+'"><button type="button" class="copy">Копировать ссылку</button><small class="copy-status" aria-live="polite"></small></details>'
            s+='</section>'
        s+='<p class="muted">Статус доступа в файле ключей, не статус онлайн. Подтверждение ядра не доказывает, какой профиль использует клиент.</p>'
    return '<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Обходус Manager</title><style>body{background:#121015;color:#f5efff;font:16px system-ui;margin:auto;max-width:760px;padding:20px}section{border:1px solid #393244;background:#201b28;border-radius:16px;padding:16px;margin:12px 0}h1{font-size:28px}h2{font-size:18px}.muted{color:#bcb1c8}input,button{background:#2e2639;color:inherit;padding:12px;border:1px solid #675477;border-radius:9px;font:inherit;max-width:100%;box-sizing:border-box}button{background:#d0b4ff;color:#241637;cursor:pointer}form{display:flex;flex-wrap:wrap;gap:8px}.actions{display:flex;flex-wrap:wrap;gap:8px}.link{width:100%;font-size:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}.metrics{display:grid;grid-template-columns:1fr 1fr;gap:10px}.metrics section{margin:0}.metrics h2{font-size:30px;margin:6px 0}.good{color:#b4ed9a}.warn{color:#ffd08c}small{color:#bcb1c8}.copy{margin:8px 0}.copy-status{display:block}button[value=delete]{background:#462b3d;color:#ffd2df}summary{cursor:pointer;padding:10px 0}main{padding-bottom:24px}</style><main>'+s+'</main><script nonce="'+e(nonce,quote=True)+'">document.querySelectorAll(".copy").forEach(b=>b.addEventListener("click",async()=>{const p=b.parentElement;const i=p.querySelector("input");const t=p.querySelector(".copy-status");try{await navigator.clipboard.writeText(i.value);t.textContent="Ссылка скопирована"}catch(e){i.select();t.textContent="Выделено — скопируйте вручную"}}));document.querySelectorAll("button[value=delete],button[value=rotate]").forEach(b=>b.addEventListener("click",e=>{if(!confirm("Подтвердить изменение доступа?"))e.preventDefault()}));</script></html>'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send(self,status,body='',headers=(),nonce=''):
        raw=body.encode(); self.send_response(status)
        for k,v in [('Content-Type','text/html; charset=utf-8'),('Cache-Control','no-store'),('Referrer-Policy','no-referrer'),('X-Content-Type-Options','nosniff'),('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-"+nonce+"'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"),('Content-Length',str(len(raw))),*headers]: self.send_header(k,v)
        self.end_headers(); self.wfile.write(raw)
    def auth(self):
        if self.headers.get('Host') not in ('127.0.0.1:8790','localhost:8790'): self.send(403,'Forbidden');return False
        if not hmac.compare_digest(self.headers.get('Authorization','').encode(),'Basic '.encode()+base64.b64encode(('admin:'+self.server.password).encode())):
            self.send(401,'Login required',[('WWW-Authenticate','Basic realm="Obhodus Manager"')]);return False
        if self.path.split('?',1)[0]!='/': self.send(404,'Not found');return False
        return True
    def render(self,status,message=''):
        nonce=secrets.token_urlsafe(24)
        with LOCK: self.send(status,page(self.server.csrf,message,nonce),nonce=nonce)
    def do_GET(self):
        if self.auth(): self.render(200)
    def do_POST(self):
        if not self.auth():return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=4096 or self.headers.get_content_type()!='application/x-www-form-urlencoded': raise ValueError('Invalid request')
            fields=parse_qs(self.rfile.read(n).decode(),strict_parsing=True,max_num_fields=6)
            if any(len(v)!=1 for v in fields.values()) or not hmac.compare_digest(fields.get('csrf',[''])[0],self.server.csrf): self.send(403,'Forbidden');return
            mutate(fields.get('action',[''])[0],fields.get('id',[''])[0],fields.get('name',[''])[0])
            self.send(303,headers=[('Location','/')])
        except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
            self.render(400,'Действие не подтверждено. Проверьте состояние синхронизации. Если ключ отозван, он не восстанавливается автоматически.')
def install():
    if os.geteuid()!=0: raise SystemExit('Run as root')
    if UNIT.exists() or STATE.exists() or APP.parent.exists(): raise SystemExit('STOP: установка уже существует, не перезаписываю.')
    import socket
    with socket.socket() as sock:
        try: sock.bind(('127.0.0.1',PORT))
        except OSError: raise SystemExit('STOP: порт 8790 занят.')
    STATE.mkdir(mode=0o700); APP.parent.mkdir(mode=0o755)
    shutil.copyfile(__file__,APP); APP.chmod(0o644)
    atomic(STATE/'password',secrets.token_urlsafe(24)+'\n')
    UNIT.write_text('''[Unit]
Description=Obhodus Manager
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /opt/obhodus-manager/manager.py serve
Restart=on-failure
RestartSec=3
UMask=0077
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/var/lib/obhodus-manager

[Install]
WantedBy=multi-user.target
''')
    for args in [('systemctl','daemon-reload'),('systemctl','enable','--now','obhodus-manager.service')]:
        subprocess.run(args,check=True)
    import time,urllib.request
    req=urllib.request.Request('http://127.0.0.1:8790/',headers={'Authorization':'Basic '+base64.b64encode(('admin:'+(STATE/'password').read_text().strip()).encode()).decode()})
    for i in range(10):
        try:
            with urllib.request.urlopen(req,timeout=3) as r:
                if r.status==200:break
        except OSError: time.sleep(1)
    else: raise SystemExit('Панель не ответила; проверьте systemctl status obhodus-manager.')
    print('PANEL READY\nURL: http://127.0.0.1:8790/\nLogin: admin\nPassword: '+(STATE/'password').read_text().strip())
    print('DIAGNOSTICS (no keys):\n'+json.dumps(diagnostic(),indent=2))
def serve():
    s=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    s.password=(STATE/'password').read_text().strip();s.csrf=secrets.token_urlsafe(32)
    s.serve_forever()
if __name__=='__main__':
    modes={'install':install,'serve':serve,'diagnose':lambda:print(json.dumps(diagnostic(),indent=2)),'attach':attach}
    if len(sys.argv)!=2 or sys.argv[1] not in modes: raise SystemExit('Usage: manager.py install|serve|diagnose|attach')
    modes[sys.argv[1]]()
)
def ring_digest():
    return hashlib.sha256(RING.read_bytes()).hexdigest()
def identity():
    r=cmd('systemctl','show',SERVICE,'-p','MainPID','-p','InvocationID')
    if r.returncode: raise ValueError('Не удалось определить процесс ядра')
    props=dict(l.split('=',1) for l in r.stdout.splitlines() if '=' in l)
    pid,inv=props.get('MainPID',''),props.get('InvocationID','')
    if not pid.isdigit() or int(pid)<=1 or not re.fullmatch('[a-f0-9]{32}',inv) or inv=='0'*32:
        raise ValueError('Не удалось определить процесс ядра')
    return {'pid':pid,'invocation':inv}
def journal_entries(*args):
    r=cmd('journalctl','-u',SERVICE,'--no-pager','-o','json',*args)
    if r.returncode: raise ValueError('Журнал ядра недоступен')
    return [json.loads(l) for l in r.stdout.splitlines() if l.strip()]
def checkpoint():
    ident=identity()
    entries=journal_entries('-n','1')
    if not entries or not entries[-1].get('__CURSOR'):
        raise ValueError('Нет контрольной точки журнала')
    return {**ident,'cursor':entries[-1]['__CURSOR']}
def read_ack(entries,check,expected,delta):
    result=None
    for entry in entries:
        if str(entry.get('_PID'))!=check['pid'] or entry.get('_SYSTEMD_INVOCATION_ID')!=check['invocation']:
            continue
        msg=entry.get('MESSAGE','')
        if not isinstance(msg,str): continue
        if 'key ring reload failed' in msg or 'SIGHUP: nothing to reload' in msg:
            raise ValueError('Ядро отклонило обновление')
        m=ACK_RE.search(msg.strip())
        if m:
            count,added,removed,closed=map(int,m.groups())
            if count!=expected or (delta is not None and (added,removed)!=delta):
                raise ValueError('Не совпадает результат обновления ключей')
            result={'count':count,'added':added,'removed':removed,'closed':closed}
    return result
def apply_record():
    try: return json.loads((STATE/'apply.json').read_text())
    except (OSError,ValueError): return {}
def confirmed():
    try:
        r=apply_record()
        return r.get('status')=='confirmed' and r.get('digest')==ring_digest() and r.get('identity')==identity()
    except (OSError,ValueError,TypeError,subprocess.SubprocessError): return False
def record_pending():
    atomic(STATE/'apply.json',json.dumps({'status':'pending'}))
def reload_confirm(check,expected,delta):
    # A timeout is ambiguous: do not restore a revoked key or send a restart.
    # No subsequent changes until an explicit resync confirms the current file.
    digest=ring_digest()
    if identity()!={'pid':check['pid'],'invocation':check['invocation']}:
        raise ValueError('Процесс ядра изменился')
    r=cmd('systemctl','kill','--kill-whom=main','--signal=HUP',SERVICE)
    if r.returncode: raise ValueError('Не удалось передать сигнал ядру')
    end=time.monotonic()+8
    while time.monotonic()<end:
        entries=journal_entries('--after-cursor='+check['cursor'])
        result=read_ack(entries,check,expected,delta)
        if result is not None:
            ident=identity()
            if ident!={'pid':check['pid'],'invocation':check['invocation']} or ring_digest()!=digest or not active(SERVICE):
                raise ValueError('Состояние ядра или файла изменилось')
            atomic(STATE/'apply.json',json.dumps({'status':'confirmed','digest':digest,'identity':ident,'result':result,'time':int(time.time())}))
            return
        time.sleep(.25)
    raise ValueError('Нет подтверждения ядра. Повторите синхронизацию.')
def resync():
    check=checkpoint()
    expected=sum(u['active'] for u in load()['users'])
    record_pending()
    reload_confirm(check,expected,None)
def mutate(action,uid,name):
    with LOCK:
        if not ready(): raise ValueError('Интеграция не активирована')
        old=RING.read_text(); doc=load(); users=doc['users']
        owner=next(u.copy() for u in users if u['owner'])
        if action=='create':
            users.append({'id':uuid.uuid4().hex,'name':name.strip(),'key':secrets.token_hex(32),'owner':False,'active':True})
        else:
            u=next((x for x in users if x['id']==uid and not x['owner']),None)
            if not u: raise ValueError('Профиль защищён или отсутствует')
            if action=='block': u['active']=False
            elif action=='enable': u['active']=True
            elif action=='rotate' and u['active']: u['key']=secrets.token_hex(32)
            elif action=='delete': users.remove(u)
            else: raise ValueError('Недопустимое действие')
        if owner!=next(x for x in users if x['owner']): raise ValueError('Ключ владельца изменён')
        validate(doc)
        atomic(STATE/'keys.backup',old)
        save(doc)
        r=cmd('systemctl','kill','--kill-whom=main','--signal=HUP',SERVICE)
        if r.returncode:
            atomic(RING,old)
            cmd('systemctl','kill','--kill-whom=main','--signal=HUP',SERVICE)
            raise ValueError('Не удалось передать сигнал. Файл восстановлен.')
        # Signal delivery is not an acknowledgement from the engine.
def page(csrf,message=''):
    e=html.escape
    def button(uid,action,label):
        return '<form method="post"><input type="hidden" name="csrf" value="'+csrf+'"><input type="hidden" name="id" value="'+uid+'"><button name="action" value="'+action+'">'+label+'</button></form>'
    d=diagnostic()
    s='<h1>Обходус Manager</h1><p class="muted">0.2 · MTS Link / olcRTC</p>'
    s+='<section><b>VPN: '+('сервис запущен' if d['vpn_active'] else 'сервис не активен')+'</b><p>Старый менеджер: '+('запущен' if d['old_manager_active'] else 'не активен')+'</p></section>'
    if message: s+='<section>'+e(message)+'</section>'
    if not ready():
        s+='<section><h2>Подключение к VPN не активировано</h2><p>Панель установлена на VPS. Действующие настройки не менялись. Управление пользователями откроется после безопасной миграции и проверки ядра.</p><pre>'+e(json.dumps(d,ensure_ascii=False,indent=2))+'</pre></section>'
    else:
        doc=load()
        s+='<section><h2>Пользователи</h2><form method="post"><input type="hidden" name="csrf" value="'+csrf+'"><input name="name" maxlength="80" required placeholder="Имя пользователя"><button name="action" value="create">Добавить</button></form></section>'
        for u in doc['users']:
            s+='<section><b>'+e(u['name'])+'</b><p>'+('Владелец · защищён' if u['owner'] else 'Разрешён' if u['active'] else 'Заблокирован')+'</p>'
            if not u['owner']:
                s+='<div class="actions">'+button(u['id'],'block' if u['active'] else 'enable','Заблокировать' if u['active'] else 'Разблокировать')
                if u['active']: s+=button(u['id'],'rotate','Новый ключ')
                s+=button(u['id'],'delete','Удалить')+'</div>'
                if u['active']: s+='<details><summary>Ссылка для подключения</summary><input class="link" readonly value="'+e(doc['prefix']+u['key']+doc['suffix'],quote=True)+'"></details>'
            s+='</section>'
        s+='<p class="muted">Статус доступа в файле ключей, не статус онлайн. Подтверждение применения ядром требует отдельной проверки.</p>'
    return '<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Обходус Manager</title><style>body{background:#121015;color:#f5efff;font:16px system-ui;margin:auto;max-width:760px;padding:20px}section{border:1px solid #393244;background:#201b28;border-radius:16px;padding:16px;margin:12px 0}h1{font-size:28px}h2{font-size:18px}.muted{color:#bcb1c8}input,button{background:#2e2639;color:inherit;padding:12px;border:1px solid #675477;border-radius:9px;font:inherit;max-width:100%;box-sizing:border-box}button{background:#d0b4ff;color:#241637;cursor:pointer}form{display:flex;flex-wrap:wrap;gap:8px}.actions{display:flex;flex-wrap:wrap;gap:8px}.link{width:100%;font-size:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}</style><main>'+s+'</main></html>'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send(self,status,body='',headers=()):
        raw=body.encode(); self.send_response(status)
        for k,v in [('Content-Type','text/html; charset=utf-8'),('Cache-Control','no-store'),('Referrer-Policy','no-referrer'),('X-Content-Type-Options','nosniff'),('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"),('Content-Length',str(len(raw))),*headers]: self.send_header(k,v)
        self.end_headers(); self.wfile.write(raw)
    def auth(self):
        if self.headers.get('Host') not in ('127.0.0.1:8790','localhost:8790'): self.send(403,'Forbidden');return False
        if not hmac.compare_digest(self.headers.get('Authorization',''),'Basic '+base64.b64encode(('admin:'+self.server.password).encode()).decode()):
            self.send(401,'Login required',[('WWW-Authenticate','Basic realm="Obhodus Manager"')]);return False
        if self.path!='/': self.send(404,'Not found');return False
        return True
    def do_GET(self):
        if self.auth():
            with LOCK: self.send(200,page(self.server.csrf))
    def do_POST(self):
        if not self.auth():return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=4096 or self.headers.get_content_type()!='application/x-www-form-urlencoded': raise ValueError('Invalid request')
            fields=parse_qs(self.rfile.read(n).decode(),strict_parsing=True,max_num_fields=6)
            if any(len(v)!=1 for v in fields.values()) or not hmac.compare_digest(fields.get('csrf',[''])[0],self.server.csrf): self.send(403,'Forbidden');return
            mutate(fields.get('action',[''])[0],fields.get('id',[''])[0],fields.get('name',[''])[0])
            self.send(303,headers=[('Location','/')])
        except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
            with LOCK: self.send(400,page(self.server.csrf,'Действие отклонено. Проверьте конфигурацию.'))
def install():
    if os.geteuid()!=0: raise SystemExit('Run as root')
    if UNIT.exists() or STATE.exists() or APP.parent.exists(): raise SystemExit('STOP: установка уже существует, не перезаписываю.')
    import socket
    with socket.socket() as sock:
        try: sock.bind(('127.0.0.1',PORT))
        except OSError: raise SystemExit('STOP: порт 8790 занят.')
    STATE.mkdir(mode=0o700); APP.parent.mkdir(mode=0o755)
    shutil.copyfile(__file__,APP); APP.chmod(0o644)
    atomic(STATE/'password',secrets.token_urlsafe(24)+'\n')
    UNIT.write_text('''[Unit]
Description=Obhodus Manager
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /opt/obhodus-manager/manager.py serve
Restart=on-failure
RestartSec=3
UMask=0077
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/var/lib/obhodus-manager

[Install]
WantedBy=multi-user.target
''')
    for args in [('systemctl','daemon-reload'),('systemctl','enable','--now','obhodus-manager.service')]:
        subprocess.run(args,check=True)
    import time,urllib.request
    req=urllib.request.Request('http://127.0.0.1:8790/',headers={'Authorization':'Basic '+base64.b64encode(('admin:'+(STATE/'password').read_text().strip()).encode()).decode()})
    for i in range(10):
        try:
            with urllib.request.urlopen(req,timeout=3) as r:
                if r.status==200:break
        except OSError: time.sleep(1)
    else: raise SystemExit('Панель не ответила; проверьте systemctl status obhodus-manager.')
    print('PANEL READY\nURL: http://127.0.0.1:8790/\nLogin: admin\nPassword: '+(STATE/'password').read_text().strip())
    print('DIAGNOSTICS (no keys):\n'+json.dumps(diagnostic(),indent=2))
def serve():
    s=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    s.password=(STATE/'password').read_text().strip();s.csrf=secrets.token_urlsafe(32)
    s.serve_forever()
if __name__=='__main__':
    modes={'install':install,'serve':serve,'diagnose':lambda:print(json.dumps(diagnostic(),indent=2)),'attach':attach}
    if len(sys.argv)!=2 or sys.argv[1] not in modes: raise SystemExit('Usage: manager.py install|serve|diagnose|attach')
    modes[sys.argv[1]]()
