#!/usr/bin/env python3
"""Obhodus Manager 1.3.33: compact access controls and separate carrier history."""
from functools import lru_cache
from calendar import monthrange
import base64, contextlib, fcntl, getpass, hashlib, hmac, html, json, os, re, secrets, shutil, sqlite3, stat, subprocess, sys, tempfile, threading, time, uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote
from urllib.request import Request, urlopen
import awg_manager, awg_panel, paired_access, paired_panel

STATE=Path('/var/lib/obhodus-manager')
APP=Path('/opt/obhodus-manager/manager.py')
UNIT=Path('/etc/systemd/system/obhodus-manager.service')
CONFIG=Path('/etc/ghostlane-rtc/mts.yaml')
BIN=Path('/opt/ghostlane-rtc/olcrtc')
RING=STATE/'keys.txt'
SERVICE='ghostlane-mts.service'
PORT=8790
KTALK_ROOM=Path('/opt/obhodus-reserve338/ktalk.room')
KTALK_SERVICE='obhodus-reserve-ktalk.service'
KTALK_STATS='http://127.0.0.1:19465/stats'
KTALK_URL=re.compile(r'https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.ktalk\.ru/[A-Za-z0-9_-]{3,64}\Z')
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
    if len(lines)<2 or lines[0]!='# obhodus-manager/v2': raise ValueError('Файл не подключён к панели')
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
def core_trial_pending():
    return (STATE/'core-trial.json').exists()
@contextlib.contextmanager
def core_operation_lock():
    fd=os.open(STATE/'core-operation.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        awg_manager.bounded_lock(fd)
        yield
    finally: os.close(fd)
def ready(display_diagnostic=None):
    if core_trial_pending(): return False
    if not (STATE/'attached').is_file(): return False
    try:
        # Mutations call ready() without an argument and always recheck live state.
        # The renderer may reuse its own fresh diagnostic only within that request.
        d=diagnostic() if display_diagnostic is None else display_diagnostic
        if not d.get('vpn_active') or not d.get('ring_configured'): return False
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
ACK_RE=re.compile(r'key ring reloaded: (\d+) keys? \(added (\d+), removed (\d+)\), closed (\d+) peers?\Z')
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
def confirmed_for_identity(ident):
    try:
        r=apply_record()
        return bool(ident and r.get('status')=='confirmed' and r.get('digest')==ring_digest() and r.get('identity')==ident)
    except (OSError,ValueError,TypeError,subprocess.SubprocessError): return False
def confirmed():
    try:
        r=apply_record()
        return r.get('status')=='confirmed' and r.get('digest')==ring_digest() and r.get('identity')==identity()
    except (OSError,ValueError,TypeError,subprocess.SubprocessError): return False
def record_pending(removing=None):
    pending={'status':'pending'}
    if removing:pending.update(removing=removing,digest=ring_digest())
    atomic(STATE/'apply.json',json.dumps(pending))
    invalidate_key_sync_snapshot()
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
    prior=apply_record()
    removing=prior.get('removing') if prior.get('status')=='pending' and prior.get('digest')==ring_digest() else None
    record_pending(removing)
    reload_confirm(check,expected,None)
def mutate(action,uid,name):
    with LOCK, core_operation_lock():
        if core_trial_pending(): raise ValueError('Идёт пробное обновление ядра')
        if not ready(): raise ValueError('Интеграция не активирована')
        if action=='sync':
            resync(); return
        if not confirmed(): raise ValueError('Сначала подтвердите синхронизацию ядра')
        old=RING.read_text(); doc=load(); users=doc['users']
        before={u['key'] for u in users if u['active']}
        owner=next(u.copy() for u in users if u['owner'])
        created=None
        if action=='create':
            if uid and not re.fullmatch('[a-f0-9]{32}',uid): raise ValueError('Некорректный запрос создания')
            created={'id':uid or uuid.uuid4().hex,'name':name.strip(),'key':secrets.token_hex(32),'owner':False,'active':True}
            users.append(created)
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
        if action!='delete':atomic(STATE/'keys.backup',old)
        if check: record_pending()
        save(doc)
        if action=='delete':
            if check:record_pending(uid)
            atomic(STATE/'keys.backup',RING.read_text())
        if check: reload_confirm(check,len(after),(len(after-before),len(before-after)))
        else:
            rec=apply_record()
            rec['digest']=ring_digest()
            atomic(STATE/'apply.json',json.dumps(rec))
        return created
def create_for_carrier(provider,request_id,name):
    if provider not in ('mtslink','ktalk','bundle') or not re.fullmatch('[a-f0-9]{32}',request_id): raise ValueError('Некорректный запрос создания')
    room=read_reserve_room() if provider in ('ktalk','bundle') else None
    if provider in ('ktalk','bundle') and not room: raise ValueError('Нет проверенной комнаты Толк')
    with LOCK:
        if not ready() or not confirmed(): raise ValueError('Сначала подтвердите синхронизацию')
        doc=load()
        if provider=='bundle' and bundle_rooms(doc,room) is None: raise ValueError('Обе комнаты должны быть настроены')
        user=next((x for x in doc['users'] if x['id']==request_id),None)
        if user is None:
            user=mutate('create',request_id,name)
        elif user['owner'] or not user['active'] or user['name']!=name.strip():
            raise ValueError('Запрос уже использован')
        # Request ID is also the profile ID: a double submit or retry cannot create a second user.
        uri=bundle_link(doc,user,room) if provider=='bundle' else ktalk_link(doc,user,room) if provider=='ktalk' else mts_link(doc,user)
        if not uri: raise ValueError('Ссылка недоступна')
        return uri
UPSTREAM='https://api.github.com/repos/ghostlane-project/olcrtc'
TAG_RE=re.compile(r'v\d+\.\d+\.\d+(?:[-.][A-Za-z0-9.-]+)?\Z')
REV_RE=re.compile(r'[a-f0-9]{40}\Z')
def installed_revision():
    go=shutil.which('go') or '/usr/local/go/bin/go'
    try:
        r=cmd(go,'version','-m',str(BIN))
        if r.returncode==0:
            m=re.search(r'vcs\.revision=([a-f0-9]{40})(?:\s|$)',r.stdout)
            dirty=re.search(r'vcs\.modified=true(?:\s|$)',r.stdout)
            if m and not dirty: return m.group(1)
    except (OSError,subprocess.SubprocessError): pass
    return ''
def github_json(path):
    req=Request(UPSTREAM+path,headers={'Accept':'application/vnd.github+json','User-Agent':'Obhodus-Manager/0.4','X-GitHub-Api-Version':'2022-11-28'})
    with urlopen(req,timeout=6) as response:
        raw=response.read(4*1024*1024+1)
        if len(raw)>4*1024*1024: raise ValueError('Response too large')
        return json.loads(raw)
def choose_release(rows):
    if not isinstance(rows,list): raise ValueError('Invalid releases')
    eligible=[r for r in rows if isinstance(r,dict) and r.get('draft') is False and isinstance(r.get('tag_name'),str) and TAG_RE.fullmatch(r['tag_name']) and isinstance(r.get('published_at'),str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z',r['published_at'])]
    if not eligible: raise ValueError('No published release')
    return max(eligible,key=lambda r:r['published_at'])
def update_record():
    try:
        r=json.loads((STATE/'upstream.json').read_text())
        return r if isinstance(r,dict) else {}
    except (OSError,ValueError): return {}
def check_updates():
    rev=installed_revision()
    record={'checked':int(time.time()),'revision':rev,'status':'unavailable'}
    try:
        rel=choose_release(github_json('/releases?per_page=10'))
        tag=rel['tag_name']
        record.update(tag=tag,published=rel['published_at'],prerelease=bool(rel.get('prerelease')),status='unknown')
        if REV_RE.fullmatch(rev):
            try:
                compare=github_json('/compare/'+rev+'...'+tag+'?per_page=1')
                status=compare.get('status')
                if status in ('ahead','behind','identical','diverged'):
                    record['status']=status
                    for k in ('ahead_by','behind_by'):
                        if type(compare.get(k)) is int and compare[k]>=0: record[k]=compare[k]
            except (OSError,ValueError,TypeError,AttributeError): pass
    except (OSError,ValueError,TypeError,AttributeError): pass
    atomic(STATE/'upstream.json',json.dumps(record))
    return record
def updates_panel(button):
    e=html.escape
    r=update_record()
    rev=installed_revision()
    status=r.get('status','unchecked')
    if r.get('revision')!=rev and r: status='unknown'
    labels={'ahead':'Есть более новая ревизия','behind':'Установленная ревизия новее релиза','identical':'Ревизия совпадает с релизом','diverged':'Ветки разошлись — нужен аудит','unknown':'Совместимость и порядок версий не подтверждены','unavailable':'GitHub недоступен или нет данных','unchecked':'Проверка ещё не выполнялась'}
    checked=r.get('checked')
    date=time.strftime('%Y-%m-%d %H:%M UTC',time.gmtime(checked)) if type(checked) is int and 0<checked<4102444800 else '—'
    tag=r.get('tag','')
    s='<section><details><summary>Обновления olcRTC</summary><p>Установленная ревизия: <b>'+e(rev[:12] or 'не определена')+'</b></p>'
    if isinstance(tag,str) and TAG_RE.fullmatch(tag):
        s+='<p>Последний опубликованный релиз: <b>'+e(tag)+'</b>'+(' · предварительный' if r.get('prerelease') else '')+'</p>'
        s+='<p><a rel="noreferrer" href="https://github.com/ghostlane-project/olcrtc/releases/tag/'+e(tag,quote=True)+'">Описание релиза</a></p>'
    s+='<p class="muted">'+e(labels.get(status,labels['unknown']))+'</p><p class="muted">Последняя проверка: '+date+'</p>'
    if status=='ahead' and type(r.get('ahead_by')) is int: s+='<p>Новых коммитов: '+str(r['ahead_by'])+'</p>'
    return s+button('','check_updates','Проверить обновления')+'<p class="muted">Только информация. Рабочее ядро не обновляется.</p></details></section>'
STATS_URL='http://127.0.0.1:9464/stats'
def key_id(key):
    return hashlib.sha256(bytes.fromhex(key)).hexdigest()[:16]
def read_stats():
    return read_stats_at(STATS_URL)
def read_stats_raw(url):
    # Only the two fixed local endpoints are used by callers. Never forward a browser-supplied URL.
    from urllib.request import build_opener, ProxyHandler
    try:
        with build_opener(ProxyHandler({})).open(url,timeout=1) as response:
            raw=response.read(1024*1024+1)
        if len(raw)>1024*1024:return None
        data=json.loads(raw)
        return data if isinstance(data,dict) else None
    except (OSError,ValueError,TypeError):return None
def read_stats_at(url):
    return validate_stats(read_stats_raw(url))
def validate_stats(d):
    def pair(p):
        return isinstance(p,dict) and all(type(p.get(k)) is int and 0<=p[k]<2**64 for k in ('up','down'))
    if not isinstance(d,dict) or d.get('link') not in ('up','down','connecting') or not pair(d.get('total')) or not isinstance(d.get('keys'),dict): return None
    if any(not isinstance(k,str) or not re.fullmatch('[a-f0-9]{16}',k) or not pair(v) for k,v in d['keys'].items()): return None
    if any(sum(v[k] for v in d['keys'].values())!=d['total'][k] for k in ('up','down')): return None
    return d
def read_reserve_room():
    # The installer owns the room. No URL from the browser, no symlink, no unbounded read.
    try:
        fd=os.open(KTALK_ROOM,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as f:
            info=os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid() or info.st_mode&0o022:
                return None
            raw=f.read(513)
        if len(raw)>512: return None
        room=raw.decode('utf-8').strip()
        return room if KTALK_URL.fullmatch(room) else None
    except (OSError,ValueError,UnicodeError): return None
MTS_LINK_NAME='LTE-MTS-Permanent'
KTALK_LINK_NAME='LTE-KTalk-Permanent'
def mts_link(doc,user):
    if not KEY.fullmatch(user['key']) or not user['active']: return None
    # Keep the existing document untouched. The suffix is only the app's display name.
    return doc['prefix']+user['key']+'$'+MTS_LINK_NAME

def ktalk_link(doc,user,room):
    # A single shared revocable AES key; only provider, transport, room and display name differ.
    if not room or not KTALK_URL.fullmatch(room) or not KEY.fullmatch(user['key']) or not user['active']:
        return None
    return 'olcrtc://ktalk?datachannel@'+room+'#'+user['key']+'$'+KTALK_LINK_NAME
BUNDLE_NAME='LTE-Permanent'
def bundle_rooms(doc,room):
    # The bundle v1 carries the room URL for each fixed transport. Never drop
    # non-default MTS transport options or silently generate a partial invite.
    prefix='olcrtc://mtslink?vp8channel@'
    mts_prefix=doc['prefix']
    if not mts_prefix.startswith(prefix) or not mts_prefix.endswith('#') or not room or not KTALK_URL.fullmatch(room):
        return None
    mts=mts_prefix[len(prefix):-1]
    if not re.fullmatch(r'https://my\.mts-link\.ru/j/[0-9]{1,32}/[0-9]{1,32}',mts): return None
    return mts,room
def bundle_link(doc,user,room):
    rooms=bundle_rooms(doc,room)
    if not rooms or not user['active'] or not KEY.fullmatch(user['key']): return None
    return 'olcrtc-bundle://v1?'+ '&'.join(k+'='+quote(v,safe='') for k,v in (('mts',rooms[0]),('ktalk',rooms[1]),('key',user['key']),('name',BUNDLE_NAME)))
def copy_bundle(uid):
    # The owner key is only returned to an authenticated administrator after
    # an explicit click. No credential appears in page HTML or logs.
    if not re.fullmatch('[a-f0-9]{32}',uid): raise ValueError('Некорректный профиль')
    with LOCK:
        if not ready() or not confirmed(): raise ValueError('Сначала подтвердите синхронизацию')
        doc=load()
        user=next((x for x in doc['users'] if x['id']==uid and x['active']),None)
        uri=bundle_link(doc,user,read_reserve_room()) if user else None
        if not uri: raise ValueError('Ссылка недоступна')
        return uri
def reserve_snapshot():
    # Browser polls the cached result; only page and existing minute collector read this port.
    room=read_reserve_room()
    if not room:
        return {'configured':KTALK_ROOM.exists() or KTALK_ROOM.is_symlink(),'running':None,'stats':None,'sync':None}
    try:
        running=active(KTALK_SERVICE)
    except (OSError,subprocess.SubprocessError): running=None
    raw=read_stats_raw(KTALK_STATS) if running else None
    stats=validate_stats(raw)
    sync=None
    # Inventory proof is independent of the traffic counters, which can disagree
    # during sampling. Retirement requires the complete, valid current list.
    proof_link=(raw or {}).get('link')
    if proof_link not in ('up','down','connecting'):proof_link=None
    ids=raw.get('ring_key_ids') if raw and proof_link=='up' else None
    if isinstance(ids,list) and 1<=len(ids)<=100 and all(isinstance(k,str) and re.fullmatch('[a-f0-9]{16}',k) for k in ids) and len(ids)==len(set(ids)):
        try: sync=set(ids)=={key_id(u['key']) for u in load()['users'] if u['active']}
        except (OSError,ValueError,KeyError,TypeError): pass
    return {'configured':True,'running':running,'stats':stats,'sync':sync,'proof_link':proof_link}
def reserve_proof_code(reserve):
    if not reserve or not reserve.get('configured'):return 'ROOM_NOT_CONFIGURED'
    if reserve.get('running') is False:return 'SERVICE_STOPPED'
    proof_link=reserve.get('proof_link',(reserve.get('stats') or {}).get('link'))
    if proof_link is None:return 'STATS_UNAVAILABLE'
    if proof_link!='up':return 'ROOM_NOT_READY'
    if reserve.get('sync') is True:return 'CONFIRMED'
    if reserve.get('sync') is False:return 'RING_MISMATCH'
    return 'RING_INVENTORY_UNAVAILABLE'
def reserve_proof_message(code):
    return {'ROOM_NOT_CONFIGURED':'Не настроена резервная комната Контур.Толк.',
            'SERVICE_STOPPED':'Контур.Толк не запущен. LTE пока недоступен.',
            'STATS_UNAVAILABLE':'Контур.Толк не вернул статистику. Повторите проверку позже.',
            'ROOM_NOT_READY':'Контур.Толк ещё подключается. Повторите синхронизацию позже.',
            'RING_MISMATCH':'Контур.Толк ещё не подтвердил текущие LTE-ключи. Повторите синхронизацию позже.',
            'RING_INVENTORY_UNAVAILABLE':'Ядро Контур.Толк не вернуло список ключей. Требуется проверка версии ядра; LTE не подтверждён.'}.get(code,'LTE не подтверждён.')
def lte_diagnostics():
    # Read-only, safe for Termius output: no names, keys, room URLs, IDs or config contents.
    try:
        mts='CONFIRMED' if ready() and confirmed() else 'UNCONFIRMED'
    except (ValueError,OSError,TypeError,KeyError,subprocess.SubprocessError):mts='UNAVAILABLE'
    try:reserve=reserve_snapshot();ktalk=reserve_proof_code(reserve)
    except (ValueError,OSError,TypeError,KeyError,subprocess.SubprocessError):ktalk='STATS_UNAVAILABLE'
    # This establishes a known *stock* candidate only, not permission to change the reserve.
    try:
        root=Path('/opt/obhodus-reserve338')
        def bounded(path,limit):
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
            with os.fdopen(fd,'rb') as f:
                st=os.fstat(f.fileno())
                if not stat.S_ISREG(st.st_mode) or st.st_size>limit:raise ValueError()
                raw=f.read(limit+1)
                if len(raw)>limit:raise ValueError()
                return raw
        wrapper=bounded(root/'reserve.py',262144)
        stock=bounded(root/'olcrtc',100*1024*1024)
        wrapper_blob=hashlib.sha1(b'blob '+str(len(wrapper)).encode()+b'\0'+wrapper).hexdigest()
        stock_hash=hashlib.sha256(stock).hexdigest()
        known_stock=wrapper_blob=='af3cc61d14edc3997588a965d281a319462711f9' and stock_hash in ('1b2010ba55de5c6b8a858e0d19cc3ba47f24c6e15f86a58a49a810b832a97cbe','26733591b7712834c7725a3b61b970baf0a157dac67ba396394b88b67a64604c') and not (root/'olcrtc-ktalk-stats').exists()
    except (ValueError,OSError):known_stock=False
    return {'MTS':mts,'KTALK':ktalk,'KNOWN_STOCK_WRAPPER_AND_BINARY':known_stock}
def reserve_label(reserve):
    if reserve is None: return 'Нет свежих данных'
    if not reserve['configured']: return 'Не настроен'
    if reserve['running'] is False: return 'Остановлен'
    link=(reserve['stats'] or {}).get('link')
    return {'up':'Доступен','down':'Связь потеряна','connecting':'Подключение'}.get(link,'Статистика недоступна')
def reserve_sync_label(reserve):
    if reserve is None: return 'Нет свежих данных'
    if not reserve['configured']: return 'Не настроен'
    if reserve.get('sync') is True: return 'Ключи синхронизированы'
    if reserve.get('sync') is False: return 'Ключи не совпадают'
    return 'Синхронизация не подтверждена'
def reserve_sync_short(reserve):
    if reserve is None or not reserve['configured']: return 'Ключи: нет данных'
    if reserve.get('sync') is True: return 'Ключи подтверждены'
    if reserve.get('sync') is False: return 'Ключи не совпадают'
    return 'Ключи не проверены'
def reserve_sync_class(reserve):
    return 'good' if reserve and reserve.get('sync') is True else 'warn' if reserve and reserve.get('sync') is False else 'muted'
def shared_key_status(mts_sync,reserve):
    ktalk_sync=reserve.get('sync') if reserve else None
    if ktalk_sync is False:
        return ('МТС не подтверждены · Толк не совпадает · изменения приостановлены' if mts_sync is False else 'Толк: ключи не совпадают','warn')
    if mts_sync is False: return 'Ключи МТС не подтверждены · изменения приостановлены','warn'
    if mts_sync is True and ktalk_sync is True: return 'Ключи подтверждены','good'
    if mts_sync is True:
        return ('МТС подтверждены · Толк не настроен' if reserve is not None and not reserve.get('configured') else 'МТС подтверждены · Толк не проверен','muted')
    if ktalk_sync is True: return 'Толк подтверждён · МТС не проверены','muted'
    return 'Ключи не проверены','muted'
def primary_state(stats,running):
    link=stats.get('link') if stats else None
    return 'Остановлен' if not running else {'up':'Доступен','down':'Связь потеряна','connecting':'Подключение'}.get(link,'Статистика недоступна')
def primary_state_class(stats,running):
    return 'good' if running and stats and stats.get('link')=='up' else 'warn'
def reserve_state_class(reserve):
    return 'good' if reserve and reserve.get('running') and reserve['stats'] and reserve['stats'].get('link')=='up' else 'warn'
def transport_label(kid,mts,ktalk):
    online=[name for name,counts in (('МТС',mts),('Толк',ktalk)) if counts is not None and counts.get(kid,0)>0]
    unknown=[name for name,counts in (('МТС',mts),('Толк',ktalk)) if counts is None]
    if online:
        return 'Онлайн · '+' + '.join(online)+(' · '+', '.join(unknown)+': нет данных' if unknown else '')
    if unknown: return 'Нет данных · '+', '.join(unknown)
    return 'Офлайн'
def session_sources(stats,running,reserve):
    mts={} if running is False else online_counts(stats)
    ktalk=None
    if reserve is not None:
        if not reserve['configured'] or reserve['running'] is False: ktalk={}
        else: ktalk=online_counts(reserve['stats'])
    return {'mtslink':mts,'ktalk':ktalk}
def transport_values(stats,running,reserve):
    sources=session_sources(stats,running,reserve)
    mts,ktalk=sources['mtslink'],sources['ktalk']
    ids=set(mts or {})|set(ktalk or {})
    return {k:transport_label(k,mts,ktalk) for k in ids},transport_label('',mts,ktalk)
def carrier_signal(kid,counts,recent):
    # A sampled active session is stronger evidence than recent completed
    # traffic. Missing session inventory never proves that an account is online.
    if counts is not None and counts.get(kid,0)>0:
        return {'label':'Онлайн','tone':'good','hint':'Активная сессия подтверждена ядром'}
    if recent is not None and kid in recent:
        return {'label':'Трафик за 5 мин','tone':'good','hint':'Недавний трафик подтверждён; это не подтверждение активной сессии'}
    if counts is not None:
        return {'label':'Нет сессии','tone':'muted','hint':'В последнем замере активная сессия не обнаружена'}
    return {'label':'Онлайн не проверен','tone':'muted','hint':'Нет данных о сессиях'+(' · нет трафика за 5 мин' if recent is not None else ' · нет свежих данных о трафике')}
def carrier_user_states(ids,sources,recents):
    return {kid:{p:carrier_signal(kid,sources.get(p),recents.get(p)) for p in ('mtslink','ktalk')} for kid in ids}
def recent_from_activity(values):
    if not values or any(v=='Нет данных' for v in values.values()): return None
    return {kid for kid,v in values.items() if v=='Недавний трафик'}
def online_counts(stats):
    # Legacy cores lack sessions. Missing/invalid data is unknown, never zero.
    if not stats or stats.get('link')!='up': return None
    counts=stats.get('sessions')
    if not isinstance(counts,dict): return None
    if any(not isinstance(k,str) or not re.fullmatch('[a-f0-9]{16}',k) or type(v) is not int or not 1<=v<=128 for k,v in counts.items()): return None
    return counts
def online_label(counts,kid):
    if counts is None: return 'Статус неизвестен'
    n=counts.get(kid,0)
    return 'Онлайн · '+str(n)+' сесс.' if n else 'Офлайн'
def byte_label(n):
    if n is None: return '—'
    for unit,scale in (('ТБ',10**12),('ГБ',10**9),('МБ',10**6),('КБ',10**3)):
        if n>=scale: return ('%.1f'%(n/scale)).replace('.',',')+' '+unit
    return str(n)+' Б'
def traffic_total(pair):
    return pair['up']+pair['down'] if pair is not None else None
def server_resources():
    result={}
    try:
        mem={}
        for line in Path('/proc/meminfo').read_text().splitlines():
            k,v=line.split(':',1)
            if k in ('MemTotal','MemAvailable'): mem[k]=int(v.split()[0])*1024
        if mem['MemTotal']>0 and 0<=mem['MemAvailable']<=mem['MemTotal']:
            result['ram_used']=mem['MemTotal']-mem['MemAvailable']; result['ram_total']=mem['MemTotal']
    except (OSError,ValueError,KeyError): pass
    try:
        disk=shutil.disk_usage('/')
        result['disk_used']=disk.used; result['disk_total']=disk.total
    except OSError: pass
    try:
        result['load']=os.getloadavg()[0]; result['cores']=os.cpu_count() or 1
        result['uptime']=int(float(Path('/proc/uptime').read_text().split()[0]))
    except (OSError,ValueError,IndexError): pass
    return result
def metric(label,value,cls='',live=''):
    return '<div class="tile"><small>'+html.escape(label)+'</small><strong data-live="'+html.escape(live,quote=True)+'" class="'+cls+'">'+html.escape(str(value))+'</strong></div>'
def resource_values(res):
    values={}
    for prefix in ('ram','disk'):
        total=res.get(prefix+'_total')
        values[prefix]=byte_label(res[prefix+'_used'])+' / '+byte_label(total) if total else '—'
    values['load']=str(round(res['load'],2))+' / '+str(res['cores'])+' CPU' if 'load' in res and 'cores' in res else '—'
    values['uptime']=str(res['uptime']//86400)+' д '+str(res['uptime']//3600%24)+' ч' if 'uptime' in res else '—'
    return values
def key_traffic(stats,kid):
    if not stats: return None
    if kid in stats['keys']: return traffic_total(stats['keys'][kid])
    ids=stats.get('ring_key_ids')
    if isinstance(ids,list) and 1<=len(ids)<=100 and all(isinstance(k,str) and re.fullmatch('[a-f0-9]{16}',k) for k in ids) and len(ids)==len(set(ids)) and kid in ids:
        return 0
    return None
def ktalk_user_values(stats):
    if not stats: return {}
    ids=set(stats['keys'])
    raw=stats.get('ring_key_ids')
    if isinstance(raw,list) and 1<=len(raw)<=100 and all(isinstance(k,str) and re.fullmatch('[a-f0-9]{16}',k) for k in raw) and len(raw)==len(set(raw)):
        ids.update(raw)
    return {k:byte_label(key_traffic(stats,k)) for k in ids}
def live_values(stats,res,running,reserve=None,mts_sync=None):
    link=stats.get('link') if stats else None
    state=primary_state(stats,running)
    counts=online_counts(stats) if running else None
    values=resource_values(res)
    values.update(online=str(len(counts)) if counts is not None else '—',traffic=byte_label(traffic_total(stats['total']) if stats else None),
                  up=byte_label(stats['total']['up'] if stats else None),
                  down=byte_label(stats['total']['down'] if stats else None),
                  state=state)
    values.update(ktalk_state=reserve_label(reserve),ktalk_sync=reserve_sync_label(reserve),ktalk_sync_short=reserve_sync_short(reserve),
                  ktalk_up=byte_label(reserve['stats']['total']['up'] if reserve and reserve['stats'] else None),
                  ktalk_down=byte_label(reserve['stats']['total']['down'] if reserve and reserve['stats'] else None))
    values['bundle_sync'],values['bundle_sync_tone']=shared_key_status(mts_sync,reserve)
    labels,default=transport_values(stats,running,reserve)
    ks=reserve['stats'] if reserve else None
    values['ktalk_traffic']=byte_label(traffic_total(ks['total']) if ks else None)
    return {'values':values,'healthy':running and link=='up','available':stats is not None,
            'transports':labels,'transport_default':default,'users':{k:byte_label(traffic_total(v)) for k,v in stats['keys'].items()} if stats else {},
            'ktalk_users':ktalk_user_values(ks),'ktalk_available':ks is not None,'ktalk_healthy':bool(ks and ks.get('link')=='up' and reserve.get('running')),'sessions':counts,'carrier_sessions':session_sources(stats,running,reserve)}
HISTORY_INTERVAL=60
HISTORY_RETENTION=90
HISTORY_LOCK=threading.Lock()
def utc_day(ts):
    return datetime.fromtimestamp(ts,timezone.utc).date()
def history_path(provider='mtslink'):
    if provider=='mtslink': return STATE/'traffic.sqlite3'
    if provider=='ktalk': return STATE/'ktalk-traffic.sqlite3'
    raise ValueError('Unknown history carrier')
def history_db(provider='mtslink'):
    db=sqlite3.connect(history_path(provider),timeout=2)
    try:
        db.execute('CREATE TABLE IF NOT EXISTS baseline (id INTEGER PRIMARY KEY CHECK(id=1), stamp INTEGER NOT NULL, epoch TEXT NOT NULL, counters TEXT NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS daily (day TEXT NOT NULL, kid TEXT NOT NULL, up INTEGER NOT NULL, down INTEGER NOT NULL, PRIMARY KEY(day,kid))')
        db.execute('CREATE TABLE IF NOT EXISTS recent_activity (kid TEXT PRIMARY KEY, stamp INTEGER NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS coverage (day TEXT PRIMARY KEY, samples INTEGER NOT NULL, gaps INTEGER NOT NULL)')
        return db
    except Exception:
        db.close()
        raise
def history_sample(stats,epoch,stamp,provider='mtslink'):
    # First observation is a baseline, not historical usage. Never infer
    # bytes that disappeared between two samples or from an unavailable API.
    if validate_stats(stats) is None or not isinstance(epoch,str) or not re.fullmatch('[a-f0-9]{32}',epoch) or epoch=='0'*32:
        raise ValueError('Invalid history sample')
    if type(stamp) is not int or stamp<=0: raise ValueError('Invalid timestamp')
    keys=stats['keys']
    if any(v[k]>2**63-1 for v in keys.values() for k in ('up','down')): raise ValueError('Counter exceeds storage range')
    day=utc_day(stamp).isoformat()
    cutoff=(utc_day(stamp)-timedelta(days=HISTORY_RETENTION-1)).isoformat()
    with HISTORY_LOCK:
        db=history_db(provider)
        try:
            with db:
                row=db.execute('SELECT stamp,epoch,counters FROM baseline WHERE id=1').fetchone()
                if row and stamp<=row[0]: return False
                gap=not row or stamp-row[0]>HISTORY_INTERVAL*3 or epoch!=row[1]
                deltas={}
                if row:
                    previous=json.loads(row[2])
                    if epoch!=row[1]:
                        deltas={kid:(v['up'],v['down']) for kid,v in keys.items()}
                    elif any(kid not in keys or any(keys[kid][k]<v[k] for k in ('up','down')) for kid,v in previous.items()):
                        # Internal reset with same service invocation: rebase.
                        # The interval is incomplete and cannot be recovered.
                        gap=True
                    else:
                        for kid,v in keys.items():
                            old=previous.get(kid,{'up':0,'down':0})
                            deltas[kid]=(v['up']-old['up'],v['down']-old['down'])
                if gap:
                    db.execute('DELETE FROM recent_activity')
                for kid,(up,down) in deltas.items():
                    if up or down:
                        if not gap:
                            db.execute('INSERT OR REPLACE INTO recent_activity VALUES(?,?)',(kid,stamp))
                        db.execute('INSERT INTO daily VALUES(?,?,?,?) ON CONFLICT(day,kid) DO UPDATE SET up=up+excluded.up,down=down+excluded.down',(day,kid,up,down))
                db.execute('INSERT INTO coverage VALUES(?,1,?) ON CONFLICT(day) DO UPDATE SET samples=samples+1,gaps=gaps+excluded.gaps',(day,int(gap)))
                db.execute('INSERT OR REPLACE INTO baseline VALUES(1,?,?,?)',(stamp,epoch,json.dumps(keys,separators=(',',':'))))
                db.execute('DELETE FROM daily WHERE day<?',(cutoff,))
                db.execute('DELETE FROM coverage WHERE day<?',(cutoff,))
                db.execute('DELETE FROM recent_activity WHERE stamp<?',(stamp-600,))
            return True
        finally: db.close()
SNAPSHOT_LOCK=threading.Lock()
SNAPSHOT=None
SNAPSHOT_MAX_AGE=90
def publish_snapshot(stats,res,stamp=None,reserve=None,mts_sync=None):
    global SNAPSHOT
    stamp=time.monotonic() if stamp is None else stamp
    with SNAPSHOT_LOCK:
        SNAPSHOT=(stamp,stats,res,reserve,mts_sync)
def invalidate_key_sync_snapshot():
    # Keep counters usable, but never carry existing proof across a key-ring operation.
    global SNAPSHOT
    with SNAPSHOT_LOCK:
        if SNAPSHOT is not None:
            stamp,stats,res,reserve,_=SNAPSHOT
            if reserve is not None: reserve=dict(reserve,sync=None)
            SNAPSHOT=(stamp,stats,res,reserve,None)
def reserve_worker_epoch():
    # The reserve supervisor may replace its single Go child without restarting
    # the systemd unit. Bind samples to its actual process lifetime, not just InvocationID.
    try:
        r=cmd('systemctl','show',KTALK_SERVICE,'-p','MainPID','-p','InvocationID')
        if r.returncode: return None
        props=dict(line.split('=',1) for line in r.stdout.splitlines() if '=' in line)
        pid=props.get('MainPID',''); inv=props.get('InvocationID','')
        if not pid.isdigit() or int(pid)<=1 or not re.fullmatch('[a-f0-9]{32}',inv) or inv=='0'*32: return None
        parent=Path('/proc')/pid
        children=(parent/'task'/pid/'children').read_text().split()
        if len(children)!=1 or not children[0].isdigit(): return None
        child=children[0]
        raw=(Path('/proc')/child/'stat').read_text()
        end=raw.rfind(')'); start=raw.find('(')
        if start<0 or end<start: return None
        name=raw[start+1:end]; fields=raw[end+2:].split()
        # Linux TASK_COMM_LEN includes a trailing NUL: both long executable
        # names are truncated to 15 bytes in /proc/<pid>/stat.
        if name not in ('olcrtc','olcrtc-ktalk-st','olcrtc-ktalk-dn') or len(fields)<20 or fields[0]=='Z' or fields[1]!=pid or not fields[19].isdigit(): return None
        return hashlib.sha256((inv+'|'+child+'|'+fields[19]).encode()).hexdigest()[:32]
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError): return None
def collect_reserve_history():
    # Do not let an unavailable reserve affect MTS history or invent a baseline.
    before=reserve_worker_epoch() if read_reserve_room() else None
    reserve=reserve_snapshot()
    if before and reserve['stats'] is not None:
        after=reserve_worker_epoch()
        if before==after:
            try: history_sample(reserve['stats'],before,int(time.time()),'ktalk')
            except (OSError,ValueError,TypeError,KeyError,sqlite3.Error): pass
        else:
            # Worker changed mid-read; do not publish stale per-key counters.
            reserve=dict(reserve,stats=None,sync=None)
    return reserve
def collect_history(publish=False):
    stats=None
    mts_sync=None
    sync_digest=None
    if publish:
        try: sync_digest=ring_digest()
        except (OSError,ValueError): pass
    try:
        before=identity()
        candidate=read_stats()
        after=identity()
        if before!=after: return False
        if publish: mts_sync=confirmed_for_identity(after)
        if candidate is None: return False
        stats=candidate
        return history_sample(stats,before['invocation'],int(time.time()))
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,subprocess.SubprocessError): return False
    finally:
        if publish:
            reserve=collect_reserve_history()
            try: same_ring=sync_digest is not None and sync_digest==ring_digest()
            except (OSError,ValueError): same_ring=False
            if not same_ring:
                mts_sync=None
                if reserve is not None: reserve=dict(reserve,sync=None)
            publish_snapshot(stats,server_resources(),reserve=reserve,mts_sync=mts_sync)
def default_ipv4_interface(routes):
    candidates=[]
    for line in routes.splitlines()[1:]:
        f=line.split()
        if len(f)<8 or f[1]!='00000000' or f[7]!='00000000': continue
        try:
            if not (int(f[3],16)&1): continue
            if re.fullmatch(r'[A-Za-z0-9_.:-]{1,15}',f[0]) and f[0]!='lo':
                candidates.append((int(f[6]),f[0]))
        except ValueError: continue
    if not candidates: return None
    metric=min(x[0] for x in candidates)
    names={name for cost,name in candidates if cost==metric}
    return next(iter(names)) if len(names)==1 else None
def network_snapshot():
    try:
        boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        routes=Path('/proc/net/route').read_text()
        iface=default_ipv4_interface(routes)
        if not iface: return None
        root=Path('/sys/class/net')/iface
        index=int((root/'ifindex').read_text())
        rx=int((root/'statistics/rx_bytes').read_text())
        tx=int((root/'statistics/tx_bytes').read_text())
        if not re.fullmatch(r'[a-f0-9-]{36}',boot) or index<=0 or min(rx,tx)<0 or max(rx,tx)>2**63-1: return None
        if int((root/'ifindex').read_text())!=index or default_ipv4_interface(Path('/proc/net/route').read_text())!=iface: return None
        return (boot+':'+str(index)+':'+iface,iface,rx,tx)
    except (OSError,ValueError): return None
def network_sample(snapshot,stamp):
    epoch,iface,rx,tx=snapshot
    day=utc_day(stamp).isoformat()
    cutoff=(utc_day(stamp)-timedelta(days=HISTORY_RETENTION-1)).isoformat()
    with HISTORY_LOCK:
        db=history_db()
        try:
            with db:
                db.execute('CREATE TABLE IF NOT EXISTS net_baseline (id INTEGER PRIMARY KEY CHECK(id=1), stamp INTEGER, epoch TEXT, iface TEXT, rx INTEGER, tx INTEGER)')
                db.execute('CREATE TABLE IF NOT EXISTS net_daily (day TEXT PRIMARY KEY, rx INTEGER, tx INTEGER, samples INTEGER, gaps INTEGER)')
                old=db.execute('SELECT stamp,epoch,iface,rx,tx FROM net_baseline WHERE id=1').fetchone()
                if old and stamp<=old[0]: return False
                comparable=old and old[1]==epoch and old[2]==iface and rx>=old[3] and tx>=old[4]
                delta=(rx-old[3],tx-old[4]) if comparable else (0,0)
                gap=not comparable or stamp-old[0]>HISTORY_INTERVAL*3
                db.execute('INSERT INTO net_daily VALUES(?,?,?,1,?) ON CONFLICT(day) DO UPDATE SET rx=rx+excluded.rx,tx=tx+excluded.tx,samples=samples+1,gaps=gaps+excluded.gaps',(day,*delta,int(gap)))
                db.execute('INSERT OR REPLACE INTO net_baseline VALUES(1,?,?,?,?,?)',(stamp,epoch,iface,rx,tx))
                db.execute('DELETE FROM net_daily WHERE day<?',(cutoff,))
            return True
        finally: db.close()
def collect_network():
    try:
        snap=network_snapshot()
        return network_sample(snap,int(time.time())) if snap else False
    except (OSError,ValueError,TypeError,sqlite3.Error,OverflowError): return False
def network_month(stamp=None):
    stamp=int(time.time()) if stamp is None else stamp
    if not (STATE/'traffic.sqlite3').exists(): return None
    try:
        db=sqlite3.connect((STATE/'traffic.sqlite3').as_uri()+'?mode=ro',uri=True,timeout=1)
        try:
            day=utc_day(stamp)
            row=db.execute('SELECT SUM(rx),SUM(tx),SUM(gaps),COUNT(*) FROM net_daily WHERE day>=? AND day<=?',(day.replace(day=1).isoformat(),day.isoformat())).fetchone()
            last=db.execute('SELECT stamp,iface FROM net_baseline WHERE id=1').fetchone()
            if not last or not row[3]: return None
            return {'rx':row[0],'tx':row[1],'gaps':row[2],'days':row[3],'stamp':last[0],'iface':last[1]}
        finally: db.close()
    except (OSError,ValueError,sqlite3.Error,OverflowError): return None
def budget_gb():
    try:
        n=json.loads((STATE/'traffic-budget.json').read_text())['gb']
        return n if type(n) is int and 1<=n<=100000 else None
    except (OSError,ValueError,TypeError,KeyError): return None
def set_budget(value):
    value=value.strip()
    if not value:
        (STATE/'traffic-budget.json').unlink(missing_ok=True)
        return
    if not re.fullmatch('[0-9]{1,6}',value) or not 1<=int(value)<=100000:
        raise ValueError('Укажите целое число от 1 до 100000 ГБ')
    atomic(STATE/'traffic-budget.json',json.dumps({'gb':int(value)}))
def network_values(d,budget,now):
    used=d['rx']+d['tx'] if d else None
    cap=budget*10**9 if budget else None
    measured=cap is not None and used is not None
    return {'net_rx':byte_label(d['rx'] if d else None),'net_tx':byte_label(d['tx'] if d else None),
            'net_total':byte_label(used),'budget':byte_label(cap),
            'budget_remaining':byte_label(max(0,cap-used) if measured else None),
            'budget_percent':('%.1f %%'%(100*used/cap)).replace('.',',') if measured else '—',
            'net_stamp':('Замер: '+d['iface']+' · '+time.strftime('%d.%m %H:%M UTC',time.gmtime(d['stamp']))) if d else 'Ожидание первого замера',
            'net_note':('Неполная история. ' if d and d['gaps'] else '')+('Данные устарели. ' if d and now-d['stamp']>180 else '')+'Не официальная квота хостинга.'}
def network_panel(csrf=''):
    budget=budget_gb()
    v=network_values(network_month(),budget,time.time())
    s='<div class="network-compact"><div class="stats-head"><h2>Трафик VPS</h2><small title="Календарный месяц, UTC">Месяц</small></div><div class="stats-grid three">'
    for key,label in (('net_rx','Входящий'),('net_tx','Исходящий'),('net_total','Суммарно')):
        s+=stats_metric(label,v[key],live=key)
    s+='</div>'
    s+='<details class="budget"'+(' open' if budget else '')+'><summary><span>Месячный бюджет</span>'+('<small>Не задан</small>' if not budget else '')+'</summary><div class="metrics triple">'
    for key,label in (('budget','Заданный бюджет'),('budget_remaining','Остаток по учтённому расходу'),('budget_percent','Учтено от бюджета')):
        s+=metric(label,v[key],live=key)
    s+='</div><form method="post" action="/"><input type="hidden" name="csrf" value="'+html.escape(csrf,quote=True)+'"><input type="number" min="1" max="100000" step="1" name="name" aria-label="Бюджет в ГБ" placeholder="ГБ в месяц" value="'+(str(budget) if budget else '')+'"><button name="action" value="set_budget">Сохранить</button></form>'
    s+='<p class="muted">Локальный ориентир, не квота Play2Go. Пустое поле отключает бюджет.</p></details></div>'
    return s
def history_worker(stop):
    while not stop.is_set():
        collect_history(publish=True)
        collect_network()
        if stop.wait(HISTORY_INTERVAL): break
def history_summary(stamp=None,provider='mtslink'):
    stamp=int(time.time()) if stamp is None else stamp
    today=utc_day(stamp)
    result={'periods':{},'days':[],'last':None}
    path=history_path(provider)
    if not path.exists(): return result
    try:
        # Read only; rendering must never create or modify the database.
        db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)
        try:
            start=(today-timedelta(days=29)).isoformat()
            rows=db.execute('SELECT day, SUM(up), SUM(down) FROM daily WHERE day>=? AND day<=? GROUP BY day',(start,today.isoformat())).fetchall()
            coverage=dict((d,(n,g)) for d,n,g in db.execute('SELECT day,samples,gaps FROM coverage WHERE day>=? AND day<=?',(start,today.isoformat())))
            byday={d:(up,down) for d,up,down in rows}
            row=db.execute('SELECT stamp FROM baseline WHERE id=1').fetchone()
            result['last']=row[0] if row else None
            for n in (1,7,30):
                days=[(today-timedelta(days=i)).isoformat() for i in range(n)]
                observed=[d for d in days if d in coverage]
                result['periods'][n]={'up':sum(byday.get(d,(0,0))[0] for d in observed),'down':sum(byday.get(d,(0,0))[1] for d in observed),'observed':len(observed),'gaps':sum(coverage[d][1] for d in observed)}
            for i in range(6,-1,-1):
                day=(today-timedelta(days=i)).isoformat()
                result['days'].append({'day':day,'bytes':sum(byday.get(day,(0,0))) if day in coverage else None})
        finally: db.close()
    except (OSError,ValueError,sqlite3.Error,OverflowError): return {'periods':{},'days':[],'last':None}
    return result
def history_values(h,now,provider='mtslink',maximum=None):
    prefix='ktalk_' if provider=='ktalk' else ''
    values={}
    for n in (1,7,30):
        p=h['periods'].get(n)
        values[prefix+'hist'+str(n)]=byte_label(p['up']+p['down']) if p and p['observed'] else '—'
    last=h.get('last')
    values[prefix+'hist_stamp']=('Замер: '+time.strftime('%d.%m %H:%M UTC',time.gmtime(last))+(' · данные устарели' if now-last>180 else '')) if last else 'Ожидание первого замера'
    days=h['days'] or [{'day':(utc_day(now)-timedelta(days=i)).isoformat(),'bytes':None} for i in range(6,-1,-1)]
    shared_scale=maximum is not None
    if maximum is None: maximum=max((d['bytes'] or 0 for d in days),default=0)
    widths=[]
    for i,d in enumerate(days):
        values[prefix+'hist_day'+str(i)]=d['day'][5:]
        values[prefix+'hist_bytes'+str(i)]=byte_label(d['bytes'])
        width=100*(d['bytes'] or 0)/maximum if maximum else 0
        widths.append(round(width,4) if shared_scale else round(width))
    return values,widths
def shared_history_pairs(now):
    # Presentation only: read independent histories once at the same UTC instant.
    mts=history_summary(now)
    ktalk=history_summary(now,'ktalk')
    maximum=max((d['bytes'] or 0 for h in (mts,ktalk) for d in h['days']),default=0)
    mp=history_values(mts,now,maximum=maximum)
    kp=history_values(ktalk,now,'ktalk',maximum=maximum)
    mp[0]['hist_scale_top']=byte_label(maximum) if maximum else ''
    mp[0]['hist_scale_mid']=byte_label(maximum//2) if maximum else ''
    return mp,kp
def stats_metric(label,value,live=''):
    e=html.escape
    return '<div class="stats-metric"><small>'+e(label)+'</small><strong data-live="'+e(live,quote=True)+'">'+e(str(value))+'</strong></div>'
def compact_history_panel(pair,provider):
    v,_=pair
    prefix='ktalk_' if provider=='ktalk' else ''
    ident='ktalk-history' if provider=='ktalk' else 'history'
    title='Толк' if provider=='ktalk' else 'МТС'
    s='<div id="'+ident+'" class="compact-history"><h3>История</h3><div class="stats-grid three" aria-label="История · '+title+'">'
    for n,label in ((1,'Сегодня'),(7,'7 дней'),(30,'30 дней')):
        k=prefix+'hist'+str(n)
        s+=stats_metric(label,v[k],live=k)
    return s+'</div></div>'
def shared_history_chart(mts_pair,ktalk_pair):
    e=html.escape
    mv=mts_pair[0]; kv=ktalk_pair[0]
    s='<section class="shared-history"><div class="stats-head"><h2>По дням</h2><small title="Дни UTC">7 дней</small></div><div class="chart-legend"><span><i class="mts-series"></i>МТС</span><span><i class="ktalk-series"></i>Толк</span></div><div class="chart-vertical" aria-label="Трафик за семь дней, общий масштаб"><div class="chart-y-axis" aria-hidden="true"><small data-live="hist_scale_top">'+e(mv.get('hist_scale_top',''))+'</small><small data-live="hist_scale_mid">'+e(mv.get('hist_scale_mid',''))+'</small><small>0</small></div><div class="shared-history-bars" role="group" aria-label="Выберите день">'
    for i in range(7):
        n=str(i)
        s+='<button type="button" class="shared-day-row" data-chart-day="'+n+'" aria-pressed="'+('true' if i==6 else 'false')+'"><span class="chart-series">'
        for pair,prefix,bar,series,title in ((mts_pair,'','data-history-bar','mts-series','МТС'),(ktalk_pair,'ktalk_','data-ktalk-history-bar','ktalk-series','Толк')):
            values,widths=pair
            value=values[prefix+'hist_bytes'+n]
            kind='missing' if value=='—' else 'zero' if value=='0 Б' else 'positive'
            s+='<span class="chart-series-row"><span class="chart-track" aria-hidden="true"><i class="'+series+'" '+bar+'="'+n+'" data-kind="'+kind+'" style="height:'+str(widths[i])+'%"></i></span><span class="sr-only">'+title+': <span data-live="'+prefix+'hist_bytes'+n+'">'+e(value)+'</span></span></span>'
        s+='</span><small class="chart-day" data-live="hist_day'+n+'">'+e(mv['hist_day'+n])+'</small></button>'
    s+='</div></div><div class="chart-selected" aria-live="polite"><small class="sr-only" data-chart-selected="day">'+e(mv['hist_day6'])+'</small><span><small>МТС</small><strong data-chart-selected="mts">'+e(mv['hist_bytes6'])+'</strong></span><span><small>Толк</small><strong data-chart-selected="ktalk">'+e(kv['ktalk_hist_bytes6'])+'</strong></span></div><small class="chart-note">— нет данных · 0 Б — замерен ноль</small><details class="screen-info chart-info"><summary>О статистике</summary>'
    for pair,prefix,title in ((mts_pair,'','МТС'),(ktalk_pair,'ktalk_','Толк')):
        vals,_=pair
        s+='<p class="muted">'+title+': <span data-live="'+prefix+'hist_stamp">'+e(vals[prefix+'hist_stamp'])+'</span></p>'
    return s+'<p class="muted">Общий масштаб для обоих транспортов. Учтённые завершённые потоки после первого замера каждого транспорта. Дни UTC, возможны пропуски при сбоях и перезапусках. Хранение 90 дней.</p></details></section>'
def carrier_stats_panel(provider,stats,pair):
    ktalk=provider=='ktalk'
    title='Толк' if ktalk else 'МТС'
    prefix='ktalk_' if ktalk else ''
    total=stats['total'] if stats else None
    s='<section class="carrier-stat" data-provider="'+provider+'"><div class="stats-head"><h2>'+title+'</h2><small title="Завершённые потоки; направления относительно клиента">С запуска</small></div><div class="stats-grid two">'
    for key,label in (('up','Отправлено'),('down','Получено')):
        s+=stats_metric(label,byte_label(total[key] if total else None),live=prefix+key)
    return s+'</div>'+compact_history_panel(pair,provider)+'</section>'
def history_panel(pair=None,provider='mtslink'):
    v,widths=pair if pair is not None else history_values(history_summary(provider=provider),time.time(),provider)
    prefix='ktalk_' if provider=='ktalk' else ''
    bar='data-ktalk-history-bar' if provider=='ktalk' else 'data-history-bar'
    title='Толк' if provider=='ktalk' else 'МТС'
    ident='ktalk-history' if provider=='ktalk' else 'history'
    s='<div id="'+ident+'"><h2>История · '+title+'</h2><div class="metrics triple">'
    for n,label in ((1,'Сегодня · UTC'),(7,'7 дней'),(30,'30 дней')):
        k=prefix+'hist'+str(n)
        s+=metric(label,v[k],live=k)
    s+='</div><div class="history-bars">'
    for i,width in enumerate(widths):
        n=str(i)
        s+='<div class="history-row"><small data-live="'+prefix+'hist_day'+n+'">'+v[prefix+'hist_day'+n]+'</small><div class="history-track"><i '+bar+'="'+n+'" style="width:'+str(width)+'%"></i></div><small data-live="'+prefix+'hist_bytes'+n+'">'+v[prefix+'hist_bytes'+n]+'</small></div>'
    s+='</div><details class="screen-info"><summary>О статистике</summary><p class="muted" data-live="'+prefix+'hist_stamp">'+html.escape(v[prefix+'hist_stamp'])+'</p>'
    return s+'<p class="muted">Учтённые завершённые потоки после первого замера этого транспорта. Дни UTC, возможны пропуски при сбоях и перезапусках. Хранение 90 дней.</p></details></div>'
def recent_activity(now=None,provider='mtslink'):
    now=int(time.time()) if now is None else int(now)
    try:
        db=sqlite3.connect(history_path(provider).as_uri()+'?mode=ro',uri=True,timeout=1)
        try:
            row=db.execute('SELECT stamp FROM baseline WHERE id=1').fetchone()
            if not row or not 0<=now-row[0]<=180: return None
            return {k for k,t in db.execute('SELECT kid,stamp FROM recent_activity WHERE stamp>=? AND stamp<=?',(now-300,now)) if re.fullmatch('[a-f0-9]{16}',k)}
        finally: db.close()
    except (OSError,ValueError,TypeError,sqlite3.Error): return None
def activity_values(doc,recent):
    if doc is None: return {'recent_count':'—','activity':{}}
    allowed={key_id(u['key']) for u in doc['users'] if u['active']}
    if recent is None: return {'recent_count':'—','activity':{kid:'Нет данных' for kid in allowed}}
    return {'recent_count':str(len(allowed&recent)),
            'activity':{kid:('Недавний трафик' if kid in recent else 'Нет недавнего трафика') for kid in allowed}}
def personal_history(doc,stamp=None,provider='mtslink'):
    if not doc: return {}
    today=utc_day(time.time() if stamp is None else stamp)
    ids={key_id(u['key']) for u in doc['users']}
    result={kid:{n:None for n in (1,7,30)} for kid in ids}
    try:
        db=sqlite3.connect(history_path(provider).as_uri()+'?mode=ro',uri=True,timeout=1)
        try:
            rows=db.execute('SELECT kid,day,up,down FROM daily WHERE day>=? AND day<=?',((today-timedelta(days=29)).isoformat(),today.isoformat()))
            for kid,day,up,down in rows:
                if kid not in result: continue
                age=(today-datetime.strptime(day,'%Y-%m-%d').date()).days
                for n in (1,7,30):
                    if 0<=age<n: result[kid][n]=(result[kid][n] or 0)+up+down
        finally: db.close()
    except (OSError,ValueError,TypeError,sqlite3.Error,OverflowError):
        return {kid:{n:None for n in (1,7,30)} for kid in ids}
    return result
def personal_values(doc,stamp=None,provider='mtslink'):
    prefix='ktalk_user_' if provider=='ktalk' else 'user_'
    return {prefix+kid+'_'+str(n):byte_label(v) for kid,periods in personal_history(doc,stamp,provider).items() for n,v in periods.items()}
def history_telemetry():
    now=time.time()
    (v,widths),(kv,kwidths)=shared_history_pairs(now)
    v.update(kv)
    v.update(network_values(network_month(),budget_gb(),now))
    try: doc=load()
    except (OSError,ValueError,KeyError,TypeError): doc=None
    v.update(personal_values(doc,now))
    v.update(personal_values(doc,now,'ktalk'))
    a=activity_values(doc,recent_activity(now))
    ka=activity_values(doc,recent_activity(now,'ktalk'))
    v['recent_count']=a['recent_count']
    v['ktalk_recent_count']=ka['recent_count']
    return {'values':v,'widths':widths,'ktalk_widths':kwidths,'activity':a['activity'],'ktalk_activity':ka['activity']}
def telemetry():
    # The existing one-minute collector owns the read-only stats snapshot.
    # Browser refreshes never invoke systemctl or query olcRTC.
    with SNAPSHOT_LOCK: snap=SNAPSHOT
    age=time.monotonic()-snap[0] if snap else None
    if snap is None or not 0<=age<=SNAPSHOT_MAX_AGE:
        data=live_values(None,{},True)
    else:
        data=live_values(snap[1],snap[2],True,snap[3],snap[4])
    data['sample_age']=int(age) if snap and 0<=age<=SNAPSHOT_MAX_AGE else None
    return data
def combined_telemetry():
    live=telemetry(); history=history_telemetry()
    a,ka=history['activity'],history['ktalk_activity']
    active_ids=set(a)|set(ka)
    recents={'mtslink':recent_from_activity(a),'ktalk':recent_from_activity(ka)}
    states=carrier_user_states(active_ids,live.get('carrier_sessions',{}),recents)
    return {'live':live,'history':history,'billing':billing_notice(),'carrier_states':states}
PLAY2GO_SERVICE_PREFIX='https://play2go.cloud/me/virtual-services/'
def parse_billing(service,due,amount):
    service,due,amount=(v.strip() for v in (service,due,amount))
    if service.startswith(PLAY2GO_SERVICE_PREFIX): service=service[len(PLAY2GO_SERVICE_PREFIX):]
    if service and not re.fullmatch('[1-9][0-9]{0,11}',service):
        raise ValueError('Укажите ссылку или номер услуги Play2Go')
    if due:
        if not re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2}',due): raise ValueError('Неверная дата')
        dt=datetime.strptime(due,'%Y-%m-%d').date()
        if not 2000<=dt.year<=2100: raise ValueError('Неверная дата')
    if amount and (not re.fullmatch('[0-9]{1,6}(?:[.,][0-9]{1,2})?',amount) or float(amount.replace(',','.'))<=0):
        raise ValueError('Неверная сумма в рублях')
    return {'service':service,'due':due,'amount':amount.replace(',','.')}
def billing_settings():
    try:
        d=json.loads((STATE/'vps-billing.json').read_text())
        return parse_billing(d['service'],d['due'],d['amount'])
    except (OSError,ValueError,TypeError,KeyError,AttributeError): return parse_billing('','','')
def set_billing(service,due,amount):
    d=parse_billing(service,due,amount)
    atomic(STATE/'vps-billing.json',json.dumps(d,ensure_ascii=False))
def next_billing_due(due):
    old=datetime.strptime(due,'%Y-%m-%d').date()
    year=old.year+(old.month==12)
    month=old.month%12+1
    return old.replace(year=year,month=month,day=min(old.day,monthrange(year,month)[1])).isoformat()
def renew_billing(expected):
    # Compare-and-set: duplicate or stale forms cannot advance a newer deadline.
    with LOCK:
        d=billing_settings()
        if not d['service'] or not d['due'] or not hmac.compare_digest(d['due'],expected):
            return False
        set_billing(d['service'],next_billing_due(d['due']),d['amount'])
        return True
def billing_label(d,today=None):
    if not d['due']: return 'Дата не указана','muted'
    today=today or utc_day(time.time())
    delta=(datetime.strptime(d['due'],'%Y-%m-%d').date()-today).days
    if delta<0: return 'Проверьте продление VPS','warn'
    if delta==0: return 'Продление VPS сегодня','warn'
    return 'Оплата VPS через '+str(delta)+' '+('дней' if 11<=delta%100<=14 else 'день' if delta%10==1 else 'дня' if 2<=delta%10<=4 else 'дней'), 'warn' if delta<=5 else 'muted'
def billing_url(d):
    return PLAY2GO_SERVICE_PREFIX+d['service'] if d['service'] else 'https://play2go.cloud/'
def billing_notice(d=None,today=None):
    d=billing_settings() if d is None else d
    label,cls=billing_label(d,today)
    date=datetime.strptime(d['due'],'%Y-%m-%d').strftime('%d.%m.%Y') if d['due'] else ''
    price=d['amount'].replace('.',',')+' ₽ / мес.' if d['amount'] else ''
    caption=' · '.join(v for v in (('Оплачен до '+date) if date else 'Срок не указан',price) if v)
    return {'text':label,'visible':cls=='warn','url':billing_url(d),'caption':caption,'due':d['due'],'date':date or '—','renew_to':next_billing_due(d['due']) if d['due'] and d['service'] else ''}
def home_billing_panel():
    n=billing_notice()
    return '<a id="home-payment" class="home-payment'+(' payment-soon' if n['visible'] else '')+'" href="'+html.escape(n['url'],quote=True)+'" target="_blank" rel="noopener noreferrer" aria-label="Оплатить VPS" title="Оплатить VPS"><span class="payment-info"><small>Оплата VPS · Play2Go</small><strong id="home-payment-text">'+html.escape(n['text'].replace('Оплата VPS через ','Через ',1))+'</strong><small id="home-payment-caption">'+html.escape(n['caption'])+'</small></span><span class="home-payment-link" aria-hidden="true"><svg class="payment-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 5 7 7-7 7"/></svg></span></a>'
FLOW_CORE_CONFIG=Path('/etc/obhodus-ip-sync/config.json')
FLOW_CORE_SCRIPT=Path('/opt/obhodus-ip-sync/ip_sync.py')
def flow_core_domain():
    try:
        d=json.loads(FLOW_CORE_CONFIG.read_text())
        if isinstance(d,dict) and set(d)=={'provider','subdomain'} and d['provider']=='duckdns' and re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',d['subdomain']):
            return d['subdomain']+'.duckdns.org'
    except (OSError,ValueError,TypeError): pass
    return ''
def flow_core_health():
    """On-demand, read-only status. No billing credentials or DDNS token."""
    from ipaddress import IPv4Address
    result={'ip':'—','dns':'Не проверено','sync':'Не проверено','vpn':'Не проверено'}
    try:
        if not flow_core_domain() or not FLOW_CORE_SCRIPT.is_file():
            return result
        r=subprocess.run(['/usr/bin/python3',str(FLOW_CORE_SCRIPT),'check'],capture_output=True,text=True,timeout=12,check=False)
        if r.returncode in (0,2):
            lines=r.stdout.splitlines()
            for line in lines:
                if line.startswith('VPS IPv4: '):
                    ip=IPv4Address(line.removeprefix('VPS IPv4: '))
                    if ip.is_global and not ip.is_multicast and not ip.is_reserved: result['ip']=str(ip)
            if result['ip']!='—':
                if r.returncode==0 and 'DNS MATCH — ничего менять не нужно' in lines: result['dns']='Совпадает'
                elif r.returncode==2 and 'DNS UPDATE REQUIRED — проверка без изменений' in lines: result['dns']='Ожидает обновления'
            required=('ghostlane-mts.service active','obhodus-reserve-ktalk.service active','amnezia-awg2 running: true')
            result['vpn']='Службы запущены' if all(x in lines for x in required) else 'Проверьте службы'
        units=subprocess.run(['systemctl','is-active','obhodus-ip-watch.service','obhodus-ip-sync.timer'],capture_output=True,text=True,timeout=3,check=False)
        result['sync']='Активна' if units.returncode==0 and units.stdout.splitlines()==['active','active'] else 'Не подтверждена'
    except (OSError,ValueError,TypeError,subprocess.SubprocessError): pass
    return result
def flow_core_panel():
    d=billing_settings()
    url=html.escape(billing_url(d),quote=True)
    label='Сменить IP' if d['service'] else 'Открыть Play2Go'
    return ('<section class="flow-core" aria-label="Flow Core"><div class="flow-core-head">'
            '<span class="flow-core-title">Flow Core <small>VPS · Play2Go</small></span>'
            '<span id="flow-core-dns" role="status" class="flow-core-status">Не проверено</span></div>'
            '<div class="flow-core-address"><strong id="flow-core-ip">—</strong><small>'+html.escape(flow_core_domain() or 'Домен не настроен')+'</small></div>'
            '<div class="flow-core-actions"><a href="'+url+'" target="_blank" rel="noopener noreferrer" title="Открыть карточку VPS Play2Go">'+label+' <span aria-hidden="true">↗</span></a>'
            '<button type="button" id="flow-core-check">Проверить</button></div>'
            '<details class="flow-core-detail-box"><summary>Дополнительно</summary><small id="flow-core-detail" role="status" hidden></small></details></section>')
def billing_banner():
    n=billing_notice()
    return '<aside class="payment-alert" id="payment-alert"'+('' if n['visible'] else ' hidden')+'><a href="'+html.escape(n['url'],quote=True)+'" target="_blank" rel="noopener noreferrer"><span id="payment-alert-text">'+html.escape(n['text'])+'</span><span class="payment-cta">Оплатить</span></a></aside>'
def billing_panel(csrf=''):
    d=billing_settings()
    label,cls=billing_label(d)
    s='<section class="billing"><div class="billing-head"><h2>VPS · Play2Go</h2></div>'
    if d['due'] or d['amount']:
        date=datetime.strptime(d['due'],'%Y-%m-%d').strftime('%d.%m.%Y') if d['due'] else '—'
        price=d['amount'].replace('.',',')+' ₽ / мес.' if d['amount'] else '—'
        s+='<div class="metrics duo">'+metric('Оплачен до',date,live='billing_due')+metric('Аренда',price)+'</div>'
    s+='<p id="billing-status" class="'+cls+'">'+html.escape(label)+'</p>'
    s+='<a class="billing-pay" href="'+billing_url(d)+'" target="_blank" rel="noopener noreferrer">Открыть оплату</a>'
    s+='<form class="renew-form" method="post" action="/" id="renew-billing"'+('' if d['due'] and d['service'] else ' hidden')+'><input type="hidden" name="csrf" value="'+html.escape(csrf,quote=True)+'"><input type="hidden" name="id" value="'+html.escape(d['due'],quote=True)+'"><button type="submit" name="action" value="renew_billing" data-renew-to="'+(next_billing_due(d['due']) if d['due'] and d['service'] else '')+'">Продлено</button></form>'
    return s+'</section>'
def alerts_panel():
    import telegram_alerts as alerts
    configured=alerts.load_config(STATE) is not None
    return '<section><details><summary>Telegram · '+('настроен' if configured else 'не настроен')+'</summary><p class="muted">Оплата, недоступность VPN, восстановление и заполнение диска. Настройка выполняется по SSH. Полное отключение VPS обнаруживает отдельный наблюдатель.</p></details></section>'
def resource_panel(res):
    s='<section id="system"><h2>Система</h2><div class="metrics">'
    for prefix,label in (('ram','RAM'),('disk','Диск')):
        total=res.get(prefix+'_total')
        if total: s+=metric(label,byte_label(res[prefix+'_used'])+' / '+byte_label(total),live=prefix)
        else: s+=metric(label,'—',live=prefix)
    s+=metric('Load average · 1 мин',str(round(res['load'],2))+' / '+str(res['cores'])+' CPU' if 'load' in res and 'cores' in res else '—',live='load')
    s+=metric('Аптайм VPS',str(res['uptime']//86400)+' д '+str(res['uptime']//3600%24)+' ч' if 'uptime' in res else '—',live='uptime')
    return s+'</div></section>'
def today_panel(pair=None,provider='mtslink'):
    v,_=pair if pair is not None else history_values(history_summary(provider=provider),time.time(),provider)
    prefix='ktalk_' if provider=='ktalk' else ''
    title='Толк' if provider=='ktalk' else 'МТС'
    return '<section class="today-card"><div class="today-primary"><small>'+title+' · сегодня, UTC</small><strong data-live="'+prefix+'hist1">'+html.escape(v[prefix+'hist1'])+'</strong></div><div class="today-secondary"><small>За 7 дней</small><strong data-live="'+prefix+'hist7">'+html.escape(v[prefix+'hist7'])+'</strong></div></section>'
def home_traffic_panel(stats,reserve,mts_history,ktalk_history):
    """Two carriers, three separately sourced periods; unknown is not zero."""
    ms=mts_history[0]; ks=ktalk_history[0]
    mt=stats['total'] if stats else None
    kt=reserve['stats']['total'] if reserve and reserve['stats'] else None
    rows=(('МТС',('hist1',ms['hist1']),('hist7',ms['hist7']),('traffic',byte_label(traffic_total(mt)))),
          ('Толк',('ktalk_hist1',ks['ktalk_hist1']),('ktalk_hist7',ks['ktalk_hist7']),('ktalk_traffic',byte_label(traffic_total(kt)))))
    e=html.escape
    content='<section class="home-traffic"><h2>Трафик</h2><table aria-label="Трафик по подключениям"><thead><tr><th scope="col"><span class="sr-only">Подключение</span></th><th scope="col" title="По UTC" aria-label="Сегодня, UTC">Сегодня</th><th scope="col">7 дней</th><th scope="col" title="С запуска ядра" aria-label="Всего с запуска ядра">Всего</th></tr></thead><tbody>'
    for title,*cells in rows:
        content+='<tr><th scope="row">'+e(title)+'</th>'+''.join('<td><strong data-live="'+k+'">'+e(v)+'</strong></td>' for k,v in cells)+'</tr>'
    return content+'</tbody></table></section>'
def dashboard(doc,stats,d,recent=None,reserve=None,krecent=None):
    total=len(paired_registry().status())
    state=primary_state(stats,d['vpn_active'])
    a=activity_values(doc,recent() if recent is not None else recent_activity())['recent_count']
    ka=activity_values(doc,krecent() if krecent is not None else recent_activity(provider='ktalk'))['recent_count']
    e=html.escape
    s='<div id="home" class="metrics">'+metric('Пользователи',total,'','user_count')
    s+='<section class="home-activity"><small>С трафиком · 5 мин</small><div class="home-activity-row"><span>МТС</span><strong data-live="recent_count">'+e(a)+'</strong></div><div class="home-activity-row"><span>Толк</span><strong data-live="ktalk_recent_count">'+e(ka)+'</strong></div></section>'
    s+='<section class="home-availability" aria-label="Доступность комнат"><div class="home-availability-row"><span>МТС</span><strong data-live="state" class="'+primary_state_class(stats,d['vpn_active'])+'">'+e(state)+'</strong></div><div class="home-availability-row"><span>Толк</span><strong data-live="ktalk_state" class="'+reserve_state_class(reserve)+'">'+e(reserve_label(reserve))+'</strong></div></section>'
    return s+'</div>'
def app_manifest():
    return {'id':'/','name':'Обходус Manager','short_name':'Обходус','lang':'ru',
            'start_url':'/#access','scope':'/','display':'standalone','background_color':'#f6f6f6',
            'theme_color':'#f6f6f6','icons':[{'src':'/?view=icon'+str(n),'sizes':str(n)+'x'+str(n),
            'type':'image/png','purpose':'any'} for n in (192,512)]}
# Approved flat switch icon: same original vector in the header, and
# exact rendered PNGs embedded for the existing favicon/PWA endpoints.
# No external assets, filters, shadows, or rendering dependencies.
def brand_svg():
    return '<svg xmlns="http://www.w3.org/2000/svg" class="brand" aria-hidden="true" viewBox="0 0 100 100"><defs> <linearGradient id="manager-switch-track" x1="16" y1="68" x2="84" y2="32" gradientUnits="userSpaceOnUse"><stop stop-color="#AC79EF"/><stop offset=".42" stop-color="#9365E5"/><stop offset="1" stop-color="#5979EF"/></linearGradient></defs><circle cx="50" cy="50" r="48" fill="#FFFFFF"/><g transform="rotate(-28 50 50)"> <rect x="17" y="32" width="66" height="36" rx="18" fill="url(#manager-switch-track)"/> <circle cx="65" cy="50" r="12.5" fill="#FFFFFF"/></g></svg>'
_SWITCH_ICON_PNGS={
    192: (
        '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'
    ),
    512: (
        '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'
    ),
}
@lru_cache(maxsize=2)
def app_icon(size):
    if size not in _SWITCH_ICON_PNGS: raise ValueError('Unsupported icon size')
    return base64.b64decode(_SWITCH_ICON_PNGS[size],validate=True)
def ui_icon(name):
    paths={
        'home':'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
        'access':'<circle cx="12" cy="8" r="3.5"/><path d="M5 21v-2a7 7 0 0 1 14 0v2"/>',
        'traffic':'<path d="M5 20V10m7 10V4m7 16v-7"/>',
        'system':'<circle cx="12" cy="12" r="3"/><path d="m9 3-.8 2.4-2.5 1L3.5 6l-2 3.5 1.8 1.8v2L1.5 15l2 3.5 2.2-.5 2.5 1L9 21h6l.8-2 2.5-1 2.2.5 2-3.5-1.8-1.7v-2l1.8-1.8-2-3.5-2.2.4-2.5-1L15 3Z"/>',
        'copy':'<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
        'plus':'<path d="M12 5v14M5 12h14"/>',
        'sun':'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42m0-14.14-1.42 1.42M6.35 17.65l-1.42 1.42"/>',
        'chevron':'<path d="m9 5 7 7-7 7"/>'
    }
    return '<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+paths[name]+'</svg>'
def nav_icon(name):
    paths={
        'home':'<rect x="3.5" y="3.5" width="6.8" height="6.8" rx="1.7"/><rect x="13.7" y="3.5" width="6.8" height="6.8" rx="1.7"/><rect x="3.5" y="13.7" width="6.8" height="6.8" rx="1.7"/><rect x="13.7" y="13.7" width="6.8" height="6.8" rx="1.7"/>',
        'access':'<circle cx="12" cy="7.5" r="3.5"/><path d="M4.5 21v-1.5a7.5 7.5 0 0 1 15 0V21"/>',
        'traffic':'<path d="M4 4v15q0 1 1 1h15M7.5 15l4-4 3.2 2.4L20 7.7"/>',
        'system':'<path d="M10 3H14L14.7 5.6 17 6.9 19.6 6.2 21.6 9.7 19.7 11.6 19.7 12.4 21.6 14.3 19.6 17.8 17 17.1 14.7 18.4 14 21H10L9.3 18.4 7 17.1 4.4 17.8 2.4 14.3 4.3 12.4 4.3 11.6 2.4 9.7 4.4 6.2 7 6.9 9.3 5.6Z"/><circle cx="12" cy="12" r="3.4"/>',
    }
    paths['awg']='<path d="M12 3 21 7v5c0 5-4 8-9 10-5-2-9-5-9-10V7l9-4Z"/><path d="m8 12 3 3 5-6"/>'
    return '<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+paths[name]+'</svg>'
def page(csrf,message='',nonce=''):
    e=html.escape
    def button(uid,action,label):
        return '<form method="post" action="/"'+(' class="delete-form"' if action=='delete' else '')+'><input type="hidden" name="csrf" value="'+csrf+'"><input type="hidden" name="id" value="'+uid+'"><button name="action" value="'+action+'">'+label+'</button></form>'
    d=diagnostic()
    stats=read_stats() if d['vpn_active'] else None
    reserve=reserve_snapshot()
    room=read_reserve_room()
    usable=ready(d)
    doc=load() if usable else None
    now=time.time()
    history_pair,ktalk_history_pair=shared_history_pairs(now)
    activity=recent_activity(now)
    kactivity=recent_activity(now,'ktalk')
    sources=session_sources(stats,d['vpn_active'],reserve)
    signals=carrier_user_states({key_id(u['key']) for u in doc['users'] if u['active']} if doc else set(),sources,{'mtslink':activity,'ktalk':kactivity})
    s=''
    if message: s+='<section role="alert">'+e(message)+'</section>'
    s+=billing_banner()
    s+='<p id="live-status" class="muted live-status" role="status"></p><div data-screen="home">'+home_billing_panel()+flow_core_panel()+dashboard(doc,stats,d,lambda:activity,reserve,lambda:kactivity)
    s+=home_traffic_panel(stats,reserve,history_pair,ktalk_history_pair)+'</div><div data-screen="access" id="access">'
    s+=paired_panel.panel(csrf,uuid.uuid4().hex)
    s+='<details class="legacy-access"><summary>Ранее созданные LTE-ключи</summary>'
    pair_ids=set(paired_access.records(STATE)) | set(paired_access.deletions(STATE))
    key_label,key_tone=shared_key_status(None,reserve)
    if core_trial_pending():
        s+='<section><h2>Пробное обновление ядра</h2><p class="warn">Изменения ключей приостановлены до завершения проверки или отката. Проверяйте VPN отдельно. Подтверждение выполняется оператором через SSH.</p></section>'
    elif not usable:
        s+='<section><h2>Подключение к VPN не активировано</h2><p>Панель установлена на VPS. Действующие настройки не менялись. Управление пользователями откроется после безопасной миграции и проверки ядра.</p><pre>'+e(json.dumps(d,ensure_ascii=False,indent=2))+'</pre></section>'
    else:
        ok=confirmed()
        bundle_ready=bundle_rooms(doc,room) is not None
        rec=apply_record()
        total=len(doc['users']); enabled=sum(u['active'] for u in doc['users'])
        s+='<h2>Пользователи <small>'+str(enabled)+' / '+str(total)+'</small></h2>'
        # MTS acknowledges the ring; the reserve supervisor automatically reads it.
        # The shared result is green only with evidence from both providers.
        key_label,key_tone=shared_key_status(ok,reserve)
        s+='<section class="sync carrier-status-card"><div class="carrier-status-row"><span class="carrier-title">МТС</span><span class="carrier-readings"><strong data-live="state" class="'+primary_state_class(stats,d['vpn_active'])+'">'+e(primary_state(stats,d['vpn_active']))+'</strong></span></div><div class="carrier-status-row"><span class="carrier-title">Толк</span><span class="carrier-readings"><strong data-live="ktalk_state" class="'+reserve_state_class(reserve)+'">'+e(reserve_label(reserve))+'</strong></span></div><div class="sync-result" role="status"'+('' if key_tone=='warn' else ' hidden')+'><strong data-sync-alert class="'+key_tone+'">'+e(key_label)+'</strong></div><div class="sync-action" data-mts-confirmed="'+('true' if ok else 'false')+'">'+button('','sync','Синхронизировать ключи')+'<small id="sync-feedback" role="status" hidden></small></div></section>'
        if ok:
            s+='<section class="create-user"><details><summary><span>Добавить пользователя</span></summary><form method="post" action="/" id="create-carrier"><input type="hidden" name="csrf" value="'+csrf+'"><input type="hidden" name="id" value="'+uuid.uuid4().hex+'"><input name="name" maxlength="80" required placeholder="Имя пользователя"><small class="muted">Один ключ · МТС и Толк</small><div class="create-carrier-actions"><button name="action" value="create_bundle" aria-label="Создать ключ"'+('' if bundle_ready else ' disabled')+'>'+ui_icon('plus')+' <span>Создать ключ</span></button></div>'+('' if bundle_ready else '<small class="warn">Настройте обе комнаты, чтобы создать единый ключ.</small>')+'<small id="create-copy-status" aria-live="polite"></small><input type="text" id="create-copy-fallback" hidden readonly aria-label="Созданная ссылка"><button type="button" id="create-copy-again" hidden>Копировать ссылку</button></form></details></section>'
        history=personal_values(doc,now)
        khistory=personal_values(doc,now,'ktalk')
        for u in doc['users']:
            if u['id'] in pair_ids:continue
            amount=traffic_total(stats['keys'].get(key_id(u['key']))) if stats else None
            kstats=reserve['stats']
            kamount=key_traffic(kstats,key_id(u['key']))
            label='Владелец' if u['owner'] else 'Доступ открыт' if u['active'] else 'Заблокирован'
            kid=key_id(u['key'])
            user_rows=''
            for provider,title,attribute,value in (('mtslink','МТС','data-user',amount),('ktalk','Толк','data-ktalk-user',kamount)):
                sig=signals.get(kid,{}).get(provider)
                status=('<small class="carrier-signal '+sig['tone']+(' session-on' if sig['tone']=='good' else '')+'" data-carrier-state="'+provider+'" data-kid="'+kid+'" title="'+e(sig['hint'],quote=True)+'">'+e(sig['label'])+'</small>') if sig else '<small class="carrier-signal muted"></small>'
                user_rows+='<span class="user-carrier-row"><small class="carrier-tag">'+title+'</small>'+status+'<strong '+attribute+'="'+kid+'">'+byte_label(value)+'</strong></span>'
            s+='<section class="user"><details><summary><span class="username"><b>'+e(u['name'])+'</b><small class="'+('muted' if u['active'] else 'blocked')+'">'+label+'</small><span class="user-carriers">'+user_rows+'</span></span></summary><small class="muted carrier-history-title">МТС</small><div class="metrics triple user-history">'+''.join(metric(label,history.get('user_'+key_id(u['key'])+'_'+str(n),'—'),live='user_'+key_id(u['key'])+'_'+str(n)) for n,label in ((1,'Сегодня'),(7,'7 дней'),(30,'30 дней')))+'</div><small class="muted carrier-history-title">Толк</small><div class="metrics triple user-history">'+''.join(metric(label,khistory.get('ktalk_user_'+key_id(u['key'])+'_'+str(n),'—'),live='ktalk_user_'+key_id(u['key'])+'_'+str(n)) for n,label in ((1,'Сегодня'),(7,'7 дней'),(30,'30 дней')))+'</div><details class="key-details"><summary>Сведения о ключе</summary><p class="muted">UTC · история текущего ключа. Суммы рядом с именем — с запуска ядра; — нет данных.</p><small>Отпечаток: '+key_id(u['key'])+'</small></details>'
            if not u['owner'] and ok:
                s+='<div class="actions">'+button(u['id'],'block' if u['active'] else 'enable','Заблокировать' if u['active'] else 'Разблокировать')
                if u['active']: s+=button(u['id'],'rotate','Новый ключ')
                s+=button(u['id'],'delete','Удалить')+'</div>'
            s+='</details>'
            if ok and u['active'] and bundle_ready:
                s+='<div class="copy-grid"><div class="quick-copy"><input class="link" hidden readonly aria-label="Единый ключ"><button type="button" class="copy" data-copy-id="'+u['id']+'" aria-label="Копировать ключ">'+ui_icon('copy')+' <span>Копировать ключ</span></button><small class="copy-status" aria-live="polite"></small></div></div>'
            elif ok and u['active'] and not bundle_ready:
                s+='<small class="muted">Единый ключ недоступен: проверьте обе комнаты</small>'
            s+='</section>'
    s+='</details></div><div data-screen="traffic" id="traffic"><h2 class="screen-title">Статистика</h2>'
    s+=carrier_stats_panel('mtslink',stats,history_pair)+carrier_stats_panel('ktalk',reserve['stats'],ktalk_history_pair)+shared_history_chart(history_pair,ktalk_history_pair)
    s+='<section class="network-stat">'+network_panel(csrf)+'</section></div><div data-screen="system">'+resource_panel(server_resources())+billing_panel(csrf)+updates_panel(button)
    s+=alerts_panel()
    s+='<section><details><summary>Дополнительно</summary><p class="muted">Manager 1.3.33 · МТС / Толк / AmneziaWG</p><p class="muted">Ключи: <strong data-live="bundle_sync" class="'+key_tone+'">'+html.escape(key_label)+'</strong></p><p class="muted">МТС подтверждает применение ключей. Толк использует этот же список автоматически; подтверждение Толка возможно только если он вернул полный совпавший список.</p><p class="muted">Load average — средняя нагрузка, не процент CPU.</p><p>VPN: '+('запущен' if d['vpn_active'] else 'остановлен')+'</p><p>Старый менеджер: '+('запущен' if d['old_manager_active'] else 'остановлен')+'</p></details></section></div>'
    s+=awg_panel.panel(csrf)
    s+='<div id="dock"><nav class="manager-nav" aria-label="Разделы"><span class="nav-selection" aria-hidden="true"></span>'+''.join('<a href="#'+k+'" aria-label="'+label+'" title="'+label+'">'+nav_icon(k)+'</a>' for k,label in (('home','Главная'),('access','Доступ'),('traffic','Статистика'),('system','Система'),('awg','AmneziaWG')))+'</nav></div>'
    return '<!doctype html><html lang="ru" data-theme="light"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><meta name="theme-color" content="#f6f6f6"><meta name="apple-mobile-web-app-capable" content="yes"><link rel="manifest" href="/?view=manifest" crossorigin="use-credentials"><link rel="apple-touch-icon" href="/?view=icon192"><link rel="icon" href="/?view=icon192"><title>Обходус Manager</title><style>body{background:#121015;color:#f5efff;font:16px system-ui;margin:auto;max-width:760px;padding:20px}section{border:1px solid #393244;background:#201b28;border-radius:16px;padding:16px;margin:12px 0}h1{font-size:28px}h2{font-size:18px}.muted{color:#bcb1c8}input,button{background:#2e2639;color:inherit;padding:12px;border:1px solid #675477;border-radius:9px;font:inherit;max-width:100%;box-sizing:border-box}button{background:#d0b4ff;color:#241637;cursor:pointer}form{display:flex;flex-wrap:wrap;gap:8px}.actions{display:flex;flex-wrap:wrap;gap:8px}.link{width:100%;font-size:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}.metrics{display:grid;grid-template-columns:1fr 1fr;gap:10px}.metrics section{margin:0}.metrics h2{font-size:30px;margin:6px 0}a{color:#d0b4ff}.good{color:#b4ed9a}.warn{color:#ffd08c}small{color:#bcb1c8}.copy{margin:8px 0}.copy-status{display:block}button[value=delete]{background:#462b3d;color:#ffd2df}summary{cursor:pointer;padding:10px 0}main{padding-bottom:92px}body{max-width:920px;background:#1a1a1a;padding:20px;scroll-behavior:smooth}header{display:flex;align-items:center;gap:12px;margin:12px 0 24px}header h1{margin:0;font-size:clamp(22px,5vw,30px)}header p{margin:4px 0}.brand,.avatar{display:grid;place-items:center;flex:none;border-radius:13px;background:#322846;color:#cfb7ff;width:44px;height:44px;font-size:26px}.brand{background:#8250dc;color:white}.tile{background:#25212d;border-radius:14px;padding:15px;min-width:0}.tile strong{display:block;font-size:clamp(18px,4vw,27px);margin-top:12px;overflow-wrap:anywhere}.history-bars{margin:18px 0}.history-row{display:grid;grid-template-columns:48px 1fr 76px;align-items:center;gap:8px;margin:9px 0}.history-row small:last-child{text-align:right}.history-track{height:8px;background:#30283e;border-radius:8px;overflow:hidden}.history-track i{display:block;height:100%;background:#cdb3ff;border-radius:8px}.user{padding:10px 12px}.user>details>summary{display:flex;list-style:none;align-items:center;gap:12px}.username{flex:1;min-width:0;overflow-wrap:anywhere}.username small{display:block;margin-top:5px}.blocked{color:#ed9999}.session-on:before,.session-off:before{content:"";display:inline-block;width:7px;height:7px;margin-right:6px;border-radius:50%;background:currentColor}nav{position:fixed;bottom:0;left:50%;transform:translateX(-50%);width:min(100%,960px);box-sizing:border-box;display:flex;justify-content:space-around;background:#202020;border-top:1px solid #393244;padding:10px 4px max(12px,env(safe-area-inset-bottom));z-index:2}nav a{text-decoration:none;text-align:center;font-size:24px;min-width:64px}nav small{display:block;font-size:12px}section{scroll-margin-top:16px}button:disabled{opacity:.55}button[name=action]{min-height:44px}@media(min-width:700px){.metrics{grid-template-columns:repeat(4,1fr)}section .metrics{grid-template-columns:repeat(2,1fr)}}[hidden]{display:none!important}*{box-sizing:border-box}body{padding-left:max(16px,env(safe-area-inset-left));padding-right:max(16px,env(safe-area-inset-right));padding-top:max(12px,env(safe-area-inset-top))}main{padding-bottom:calc(92px + env(safe-area-inset-bottom))}button:focus-visible,a:focus-visible,summary:focus-visible,input:focus-visible{outline:2px solid #cdb3ff;outline-offset:3px}nav a[aria-current]{color:#fff}nav a{min-height:44px;display:grid;align-content:center}input[name=name]{flex:1;min-width:0}form input[type=hidden]{display:none}.user>details>summary>span{min-width:0}@media(max-width:380px){.tile{padding:10px}.user>details>summary{gap:7px}.avatar{width:34px;height:34px}section{padding:12px}}@media(prefers-reduced-motion:reduce){body{scroll-behavior:auto}}.live-status{font-size:12px;margin:0 0 16px}.overview .tile{padding:10px 0;background:none}.sync{padding:4px 14px}.sync summary{font-size:14px}header{margin-bottom:16px}nav a[aria-current]{background:#352945;border-radius:12px;color:#e3d3ff}nav a{flex:1;padding:4px}nav{gap:4px;padding-left:8px;padding-right:8px}.user{margin:8px 0}.username small{font-size:12px}.tile{padding:12px}.tile strong{margin-top:7px}h2 small{font-weight:400;margin-left:8px}main{max-width:760px;margin:auto}.metrics.triple{grid-template-columns:repeat(3,minmax(0,1fr))}.metrics.triple .tile{padding:9px}.metrics.triple .tile strong{font-size:clamp(14px,3.8vw,22px)}.metrics.triple .tile small{font-size:11px}.stat-group,.budget{margin-top:16px;border-top:1px solid #393244;padding-top:12px}.budget form{margin-top:12px}.history-row{margin:6px 0}.history-bars{margin:12px 0}section p{font-size:14px;line-height:1.45}section summary{min-height:36px}header h1{font-size:clamp(20px,5vw,27px)}.username small{line-height:1.35}.billing-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:12px}.billing-head h2{margin:0 0 3px}.billing-mark{color:#cdb3ff;font-size:23px}.billing-pay{display:flex;align-items:center;justify-content:space-between;background:#d0b4ff;color:#241637;border-radius:10px;padding:12px 14px;min-height:44px;text-decoration:none;font-weight:600}.billing-settings{margin-top:12px}.billing-settings form{display:grid;grid-template-columns:1fr;gap:10px}.billing-settings label{display:grid;gap:4px;font-size:13px;color:#bcb1c8}.billing-settings input{width:100%;min-width:0}.billing-settings summary{font-size:14px}.home-billing{display:flex;align-items:center;justify-content:space-between;text-decoration:none;padding:14px 4px;min-height:44px}.quick-copy{display:grid;gap:4px;padding-top:5px;border-top:1px solid #393244}.quick-copy .copy{margin:4px 0;min-height:44px;background:#352945;color:#e3d3ff;border-color:#554363}.copy-status:empty{display:none}.create-user{padding:5px 14px}.create-user summary{color:#d0b4ff;font-weight:600}.create-user form{padding-bottom:10px}.user-history{margin-top:8px}.key-details{margin-bottom:10px}.key-details summary{font-size:13px;color:#bcb1c8}.actions button{font-size:14px}.user>details>summary>span[data-user]{font-variant-numeric:tabular-nums;white-space:nowrap;font-size:14px}/* 1.1.1: one affordance per control; keep 44px interactive targets. */ body{background:#1a1a1a;padding-top:max(8px,env(safe-area-inset-top))} header{gap:10px;margin:6px 0 10px}header h1{font-size:clamp(20px,5vw,25px)}header p{font-size:12px;margin:2px 0}.brand{width:40px;height:40px;border-radius:12px} h2{font-size:17px;margin:0 0 10px}section{margin:8px 0;padding:12px;border-color:#393244;border-radius:14px}section p{margin:8px 0;font-size:13px}.live-status{margin:0 0 10px} .metrics{gap:8px}.tile{padding:10px;border-radius:11px}.tile strong{margin-top:5px}.overview .tile{padding:2px 0}.overview h2{margin-bottom:3px}.overview p{margin-bottom:0} summary{list-style:none;display:flex;align-items:center;gap:8px;min-height:44px;padding:8px 0}summary::-webkit-details-marker{display:none}summary::marker{content:""}summary::after{content:"";width:7px;height:7px;border-right:1.6px solid currentColor;border-bottom:1.6px solid currentColor;transform:rotate(-45deg);margin:0 3px 0 auto;flex:none;opacity:.65}details[open]>summary::after{transform:rotate(45deg)}.create-user summary::after,.user>details>summary::after{display:none}.create-user summary .ui-icon{transition:transform .15s}.create-user details[open]>summary .ui-icon{transform:rotate(45deg)} .ui-icon{width:20px;height:20px;flex:none;vertical-align:middle}.create-user{padding:0 12px}.create-user summary{justify-content:flex-start}.create-user form{padding-bottom:10px}.sync{padding:0 12px} .user{padding:6px 10px;margin:6px 0}.user>details>summary{gap:9px;padding:6px 0;min-height:48px}.avatar{width:34px;height:34px;border-radius:10px}.avatar .ui-icon{width:18px;height:18px}.username small{margin-top:3px} .quick-copy{border:0;padding:0;gap:2px}.quick-copy .copy{display:flex;align-items:center;justify-content:center;gap:7px;margin:2px 0 4px;min-height:44px;padding:8px;background:#30263e;border:0}.quick-copy .copy .ui-icon{width:17px;height:17px}.user-history{margin-top:4px}.key-details{margin:0 0 6px}.key-details summary{min-height:44px}.actions{gap:6px}.actions button{padding:8px 10px} .stat-group,.budget{border:0;padding-top:0;margin-top:12px}.history-bars{margin:8px 0}.history-row{margin:5px 0}.billing-head{margin-bottom:8px}.billing-settings{margin-top:4px}.home-billing{padding:8px 4px} nav{border-top:0;background:#222025;box-shadow:0 -1px 0 #343039;padding:6px 8px max(6px,env(safe-area-inset-bottom))}nav a{font-size:14px;min-height:48px;min-width:0;justify-items:center;gap:3px}nav a .ui-icon{width:21px;height:21px}nav small{font-size:11px}nav a[aria-current] small{color:#e3d3ff}main{padding-bottom:calc(76px + env(safe-area-inset-bottom))} @media(prefers-reduced-motion:reduce){.create-user summary .ui-icon{transition:none}}/* 1.1.2 final visual rhythm */ :root{--surface:#242128;--edge:#39343f;--space:12px;--radius:14px;--control:48px}body{background:#1a191c;padding-left:max(16px,env(safe-area-inset-left));padding-right:max(16px,env(safe-area-inset-right))}header{margin:8px 0 12px}.brand{width:44px;height:44px;background:none;border-radius:11px}section{background:var(--surface);border:1px solid var(--edge);border-radius:var(--radius);padding:var(--space);margin:10px 0}section h2{margin:0 0 10px}.metrics,.metrics.triple{gap:8px;align-items:stretch}.metrics.duo{grid-template-columns:repeat(2,minmax(0,1fr))}.tile{display:flex;flex-direction:column;justify-content:space-between;min-height:76px;background:#302a37;border-radius:11px;padding:12px}.tile small{font-size:12px;line-height:1.3}.tile strong{font-size:clamp(16px,4.1vw,22px);line-height:1.2}.metrics.triple .tile{min-height:72px;padding:10px}.overview .tile{min-height:0;background:none}.sync,.create-user{padding:0 12px;margin:8px 0}.sync>details>summary,.create-user>details>summary{min-height:var(--control);padding:0;gap:8px;font-size:14px;font-weight:600;line-height:1.35}.sync>details>summary::after{margin-right:4px}.create-user>details>summary span{flex:1}.create-user>details[open] form,.sync>details[open] form{padding-bottom:12px}.create-user input,.create-user button{min-height:var(--control)}.user{padding:8px 12px;margin:8px 0}.user>details>summary{min-height:52px;padding:6px 0}.user .avatar{background:#393044}.quick-copy .copy{margin:4px 0 0;min-height:var(--control);border-radius:11px}.actions{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px}.actions form,.actions button{width:100%;min-height:var(--control)}.actions button{margin:0}.billing-pay{min-height:var(--control);border-radius:11px}.billing-note{font-size:12px!important;margin-bottom:0}.payment-alert{margin:0 0 12px;background:#40252f;border:1px solid #774452;border-radius:12px}.payment-alert a{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px;color:#ffd2d9;min-height:48px;font-size:14px;text-decoration:none}.payment-cta{flex:none;font-weight:600}.payment-alert[hidden]{display:none!important}.live-status{margin:0 0 8px}nav a{min-height:48px}.home-billing{min-height:48px;padding:10px 12px;background:var(--surface);border-radius:var(--radius);margin:10px 0}.billing-head{margin:0}.billing-head h2{margin:0 0 10px}@media(max-width:360px){.metrics.triple .tile{padding:8px}.metrics.triple .tile strong{font-size:14px}.user>details>summary{gap:6px}}.home-payment{display:flex;align-items:center;justify-content:space-between;gap:12px;background:var(--surface);border:1px solid var(--edge);border-radius:var(--radius);padding:12px;margin:10px 0;text-decoration:none;color:#f5efff;min-height:88px}.payment-info{display:grid;gap:4px;min-width:0}.payment-info strong{font-size:clamp(18px,4.8vw,22px);line-height:1.2}.payment-info small{font-size:12px;line-height:1.3}.home-payment-link{flex:none;font-size:13px;font-weight:600;color:#d0b4ff}.home-payment.payment-soon{background:#40252f;border-color:#774452}.payment-soon strong,.payment-soon .home-payment-link{color:#ffd2d9}/* 1.1.4 semantic appearance */ :root{color-scheme:dark;--page:#1a191c;--surface:#242128;--edge:#39343f;--tile:#302a37;--ink:#f5efff;--muted:#bcb1c8;--accent:#d0b4ff;--control-bg:#2e2639;--control-edge:#675477;--primary:#d0b4ff;--primary-ink:#241637;--soft:#30263e;--soft-ink:#e3d3ff;--nav:#222025;--nav-active:#352945;--good:#b4ed9a;--warn:#ffd08c;--blocked:#ed9999;--danger-bg:#462b3d;--danger-ink:#ffd2df;--track:#30283e;--bar:#cdb3ff;--focus:#cdb3ff;}@media(prefers-color-scheme:light){:root:not([data-theme]){color-scheme:light;--page:#f3f2f5;--surface:#ffffff;--edge:#dedbe4;--tile:#efedf3;--ink:#25222c;--muted:#625c6b;--accent:#6440ad;--control-bg:#f0edf5;--control-edge:#cbc3d8;--primary:#d9c7ff;--primary-ink:#302047;--soft:#ece4fb;--soft-ink:#51348a;--nav:#ffffff;--nav-active:#e9dffb;--good:#35651d;--warn:#8b4e00;--blocked:#a3283d;--danger-bg:#fbe5e9;--danger-ink:#922a3f;--track:#e2dce9;--bar:#8256cf;--focus:#7045ba;}}:root[data-theme=light]{color-scheme:light;--page:#f3f2f5;--surface:#ffffff;--edge:#dedbe4;--tile:#efedf3;--ink:#25222c;--muted:#625c6b;--accent:#6440ad;--control-bg:#f0edf5;--control-edge:#cbc3d8;--primary:#d9c7ff;--primary-ink:#302047;--soft:#ece4fb;--soft-ink:#51348a;--nav:#ffffff;--nav-active:#e9dffb;--good:#35651d;--warn:#8b4e00;--blocked:#a3283d;--danger-bg:#fbe5e9;--danger-ink:#922a3f;--track:#e2dce9;--bar:#8256cf;--focus:#7045ba;}html,body{background:var(--page);color:var(--ink)}section{background:var(--surface);border-color:var(--edge)}.tile{background:var(--tile)}.overview .tile{background:none}.muted,small,.username small.muted,.key-details summary{color:var(--muted)}a,.create-user summary{color:var(--accent)}input,select{background:var(--control-bg);border-color:var(--control-edge);color:var(--ink)}input::placeholder{color:var(--muted);opacity:1}button,.billing-pay{background:var(--primary);border-color:var(--control-edge);color:var(--primary-ink)}.quick-copy .copy,.user .avatar{background:var(--soft);color:var(--soft-ink)}button[value=delete]{background:var(--danger-bg);color:var(--danger-ink)}.good{color:var(--good)}.warn{color:var(--warn)}.blocked{color:var(--blocked)}.history-track{background:var(--track)}.history-track i{background:var(--bar)}nav{background:var(--nav);box-shadow:0 -1px 0 var(--edge)}nav a{color:var(--muted)}nav a[aria-current]{background:var(--nav-active);color:var(--soft-ink)}nav a[aria-current] small{color:var(--soft-ink)}button:focus-visible,a:focus-visible,summary:focus-visible,input:focus-visible{outline-color:var(--focus)}.header-title{flex:1;min-width:0}.theme-toggle{flex:none;display:grid;place-items:center;width:44px;height:44px;padding:0;background:var(--surface);color:var(--ink);border:1px solid var(--edge);border-radius:12px}.theme-options{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px;background:var(--tile);border-radius:12px;padding:4px}.theme-options button{min-width:0;min-height:44px;border:0;border-radius:9px;padding:6px 2px;background:transparent;color:var(--muted);font-size:13px}.theme-options button[aria-pressed=true]{background:var(--surface);color:var(--ink);box-shadow:0 1px 3px #0002;font-weight:600}.home-payment{background:#c9f36b;color:#24320f;border-color:#c9f36b;padding:15px;min-height:102px;margin:0 0 12px}.payment-info strong{font-size:clamp(25px,6.6vw,32px);font-weight:750;letter-spacing:-.025em;line-height:1.12}.payment-info small{color:#394b1b;font-size:12px}.home-payment-link{color:#24320f;background:#24320f12;border-radius:9px;padding:10px 12px}.home-payment.payment-soon{background:#ffe0e4;color:#821e34;border-color:#edb3bf}.payment-soon strong,.payment-soon .home-payment-link{color:#821e34}.payment-soon .payment-info small{color:#793448}.payment-soon .home-payment-link{background:#821e3410}.payment-alert{background:#40252f;border-color:#774452}.payment-alert a{color:#ffd2d9}:root[data-theme=light] .payment-alert{background:#ffe0e4;border-color:#edb3bf}:root[data-theme=light] .payment-alert a{color:#821e34}@media(max-width:360px){.home-payment{gap:7px;padding:12px}.home-payment-link{padding:9px 7px}.payment-info strong{font-size:24px}.header-title h1{font-size:18px}}/* 1.2.0 release design system */ :root{--surface:#242228;--tile:#2e2b33;--edge:#39363f;--lime-state:#c9f36b;--nav-glass:rgba(36,34,40,.94);--nav-shadow:0 6px 26px #0005;--active-border:#64547d}:root[data-theme=light]{--surface:#fff;--tile:#f3f2f5;--edge:#e0dee5;--lime-state:#526e16;--nav-glass:rgba(255,255,255,.94);--nav-shadow:0 6px 24px #30204718;--active-border:#d5c6ef}@media(prefers-color-scheme:light){:root:not([data-theme]){--surface:#fff;--tile:#f3f2f5;--edge:#e0dee5;--lime-state:#526e16;--nav-glass:rgba(255,255,255,.94);--nav-shadow:0 6px 24px #30204718;--active-border:#d5c6ef}}header{margin:8px 0 16px}.header-title h1{font-size:clamp(20px,5vw,25px);letter-spacing:-.035em}.live-status:empty{display:none}.live-status:not(:empty){padding:8px 10px;margin-bottom:10px;border:1px solid var(--edge);border-radius:10px;background:var(--surface)}section{padding:14px;margin:10px 0;border-radius:16px;border:1px solid var(--edge)}#home .tile{background:var(--surface);border:1px solid var(--edge);border-radius:16px;min-height:84px;padding:13px}#home{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}#home .tile strong{font-size:clamp(17px,4.2vw,24px);letter-spacing:-.02em}#home [data-live=state].good{color:var(--lime-state)}.today-card{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:100px;margin:10px 0}.today-card small{display:block;font-size:12px;line-height:1.35}.today-card strong{display:block;font-variant-numeric:tabular-nums;letter-spacing:-.035em;margin-top:7px}.today-primary{min-width:0;flex:1}.today-primary strong{font-size:clamp(25px,6.6vw,34px);line-height:1.12;overflow-wrap:anywhere}.today-secondary{flex:none;padding-left:13px;border-left:1px solid var(--edge);max-width:43%}.today-secondary strong{font-size:clamp(16px,4.5vw,22px);overflow-wrap:anywhere}.home-payment{background:linear-gradient(115deg,#465f13,#53701c);border-color:#688a24;color:#fff;box-shadow:inset 0 3px 0 #c9f36b;padding:15px;margin-bottom:10px;border-radius:16px}.home-payment .payment-info small,.home-payment .payment-info strong,.home-payment .home-payment-link{color:#fff}.home-payment .home-payment-link{background:#ffffff20;border:1px solid #ffffff36}.home-payment.payment-soon{background:#842b40;color:#fff;border-color:#a44c60;box-shadow:inset 0 3px 0 #ffc1cc}.home-payment.payment-soon .payment-info small,.home-payment.payment-soon .payment-info strong,.home-payment.payment-soon .home-payment-link{color:#fff}.screen-info{margin-top:5px}.screen-info>summary{min-height:36px;font-size:12px;color:var(--muted);padding:4px 0}.screen-info>p{font-size:12px}.stat-caption{display:block;margin:7px 0 14px}.stat-group{margin-top:14px}.history-row{margin:5px 0}.sync,.create-user{padding:0 14px}.user{padding:10px 14px;margin:8px 0}.username small{margin-top:2px}.quick-copy .copy{min-height:44px;font-size:14px;background:var(--tile);color:var(--accent);border:1px solid var(--edge)}.user .avatar{background:var(--tile);color:var(--accent)}.metrics .tile{border:1px solid var(--edge)}.billing-pay{justify-content:center}.billing .tile{min-height:72px}nav{bottom:max(8px,env(safe-area-inset-bottom));width:min(calc(100% - 24px),736px);padding:5px;gap:4px;border:1px solid var(--edge);border-radius:22px;background:var(--nav);box-shadow:var(--nav-shadow)}@supports ((backdrop-filter:blur(8px)) or (-webkit-backdrop-filter:blur(8px))){nav{background:var(--nav-glass);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}}nav a{min-height:51px;border-radius:16px;padding:5px 2px;gap:4px}nav a[aria-current]{background:var(--nav-active);border-radius:16px;box-shadow:inset 0 0 0 1px var(--active-border)}nav small{font-size:11px}main{padding-bottom:calc(90px + env(safe-area-inset-bottom))}@media(max-width:360px){.today-card{padding:12px;gap:8px}.today-secondary{padding-left:9px}#home .tile{padding:10px}.home-payment{padding:12px}}@media(prefers-reduced-transparency:reduce){nav{backdrop-filter:none;-webkit-backdrop-filter:none;background:var(--nav)}}:root[data-active-screen=home] .payment-alert{display:none!important}.home-payment:focus-visible{outline-offset:3px}.home-payment .home-payment-link{background:#ffffff12}.home-payment.payment-soon .home-payment-link{background:#ffffff12}/* 1.2.1 brand and navigation refinements */.home-payment{background:#c9f36b;color:#24320f;border:0;box-shadow:none}.home-payment .payment-info small{color:#394b1b}.home-payment .payment-info strong,.home-payment .home-payment-link{color:#24320f}.home-payment .home-payment-link{background:#b4db5c;border:0}.home-payment.payment-soon{background:#ffe0e4;color:#821e34;border:0;box-shadow:none}.home-payment.payment-soon .payment-info small,.home-payment.payment-soon .payment-info strong,.home-payment.payment-soon .home-payment-link{color:#821e34}.home-payment.payment-soon .home-payment-link{background:#821e3410}#home [data-live=state].good{display:inline-block;align-self:flex-start;background:#c9f36b;color:#24320f;border-radius:8px;padding:4px 7px;font-size:clamp(14px,3.8vw,20px);line-height:1.2;overflow-wrap:normal}nav a{-webkit-tap-highlight-color:transparent;touch-action:manipulation}html{scroll-behavior:auto}body{scroll-behavior:auto}main>div[data-screen][hidden]{display:none!important}.user [data-user]{font-weight:600}.today-card{min-height:94px}.today-secondary{border-left:0;padding-left:8px}.screen-info>summary{min-height:36px}@media(max-width:360px){#home [data-live=state].good{font-size:13px;padding:4px 5px}}/* 1.2.5 final brand */.home-payment .payment-info small,.home-payment .payment-info strong,.home-payment .home-payment-link{color:#202c24}.home-payment .home-payment-link{background:#a5cd47;border:0}.home-payment .payment-info small,.home-payment .payment-info strong,.home-payment .home-payment-link{text-shadow:none}.home-payment.payment-soon .payment-info small,.home-payment.payment-soon .payment-info strong,.home-payment.payment-soon .home-payment-link{color:#821e34;text-shadow:none}.home-payment.payment-soon .home-payment-link{background:#821e3410}#home [data-live=state].good{display:block;align-self:auto;background:none;color:#b1e54b;border-radius:0;padding:0;font-size:clamp(15px,4vw,21px);line-height:1.2} :root[data-theme=light] #home [data-live=state].good{text-shadow:none}@media(prefers-color-scheme:light){:root:not([data-theme]) #home [data-live=state].good{text-shadow:none}}.renew-form{margin-top:8px}.renew-form button{width:100%;min-height:44px;background:var(--tile);color:var(--accent);border:1px solid var(--edge);border-radius:11px;font-size:14px}.billing{padding-bottom:14px}#create-carrier{display:grid;grid-template-columns:minmax(0,1fr);gap:8px}#create-carrier input{min-width:0;width:100%}.create-carrier-actions{display:grid;grid-template-columns:minmax(0,1fr);gap:7px}.create-carrier-actions button{width:100%;min-width:0;min-height:44px;display:flex;align-items:center;justify-content:center;gap:6px;padding:8px 5px;line-height:1.15;font-size:13px;border:0;border-radius:11px;white-space:normal}.create-carrier-actions button .ui-icon{width:16px;height:16px;flex:none}.carrier-status{overflow-wrap:anywhere}.username [data-transport]{overflow-wrap:anywhere;white-space:normal}.quick-copy .copy{width:100%;overflow-wrap:anywhere}.copy-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:7px;align-items:start}.copy-grid:has(>.quick-copy:only-child){grid-template-columns:1fr}.copy-grid .quick-copy{min-width:0}.copy-grid .copy{font-size:13px;min-width:0;min-height:44px;padding:8px 5px;gap:6px;line-height:1.15;border:0;border-radius:11px;width:100%;margin:0}.copy-grid .copy .ui-icon{width:16px;height:16px;flex:none}.copy-grid .copy-status{font-size:11px;overflow-wrap:anywhere}.copy-grid input{min-width:0;width:100%}.actions{grid-template-columns:repeat(2,minmax(0,1fr))}.actions .delete-form{grid-column:1/-1}.actions button{white-space:normal;overflow-wrap:anywhere;min-height:44px}.actions form{min-width:0}.user-traffic{display:grid;grid-template-columns:auto auto;gap:2px 6px;align-items:center;font-size:12px;white-space:nowrap;flex:none}.user-traffic small{font-size:10px}.carrier-history-title{display:block;margin:8px 0 2px}.user-history{margin-top:0}@media(max-width:360px){.user-traffic{font-size:11px;gap:2px 3px}.copy-grid .copy{font-size:12px}.actions button{font-size:12px;padding:7px 4px}}/* Compact carrier dashboard and access status card. */#home .tile:has([data-live=state]),#home .tile:has([data-live=ktalk_state]){padding-inline:8px}#home [data-live=state].good,#home [data-live=ktalk_state].good{display:block;align-self:auto;background:none;color:#b1e54b;text-shadow:none;border-radius:0;padding:0;font-size:clamp(11px,3.45vw,18px);line-height:1.2;letter-spacing:-.025em;white-space:nowrap;overflow-wrap:normal}#home [data-live=state]:not(.good),#home [data-live=ktalk_state]:not(.good){font-size:clamp(13px,3.8vw,20px);line-height:1.2}.home-traffic{margin:10px 0;padding:13px 12px}.home-traffic h2{margin:0 0 10px;font-size:16px;line-height:1.2}.home-traffic table{width:100%;border-collapse:collapse;table-layout:fixed;font-variant-numeric:tabular-nums}.home-traffic th,.home-traffic td{padding:9px 3px;text-align:right;vertical-align:middle;line-height:1.15}.home-traffic th:first-child{width:29%;text-align:left}.home-traffic thead th{padding-top:2px;color:var(--muted);font-size:11px;font-weight:500;vertical-align:bottom}.home-traffic thead small{display:block;font-size:9px;margin-top:1px}.home-traffic tbody th,.home-traffic tbody td{border-top:1px solid var(--edge)}.home-traffic tbody th{font-size:12px;font-weight:550;overflow-wrap:normal}.home-traffic td strong{font-size:clamp(12px,3.5vw,16px);font-weight:650;letter-spacing:-.035em;white-space:nowrap}.home-traffic .traffic-caption{display:block;margin:4px 3px 0;font-size:10px;line-height:1.3}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}.carrier-status-card{padding:4px 12px}.carrier-status-card>details>summary,.carrier-status-row{display:flex;align-items:center;gap:8px;min-height:44px;padding:8px 0;box-sizing:border-box;font-size:13px;line-height:1.2}.carrier-status-card>details>summary{min-height:44px;padding:8px 0}.carrier-status-row{border-top:1px solid var(--edge)}.carrier-title{font-weight:600;white-space:nowrap;flex:none}.carrier-readings{display:grid;min-width:0;flex:1;justify-items:end;gap:3px;text-align:right;font-size:12px;line-height:1.2}.carrier-readings strong{font-size:12px;font-weight:600;overflow-wrap:normal}.carrier-readings small{font-size:11px;line-height:1.2;overflow-wrap:normal}.carrier-row-spacer{width:10px;margin-right:4px;flex:none}.carrier-status-card>details>summary::after{margin-left:0;margin-right:4px}.carrier-status-card .sync-detail{margin:6px 0;font-size:12px;line-height:1.3}.carrier-status-card details form{margin-top:5px}.user>details>summary{gap:7px;padding:5px 0}.username small{margin-top:2px;line-height:1.25}.user .quick-copy .copy{margin:4px 0 0}@media(max-width:360px){.home-traffic{padding:11px 9px}.home-traffic th,.home-traffic td{padding:8px 2px}.home-traffic tbody th{font-size:11px}.home-traffic td strong{font-size:11px}.carrier-status-card{padding:3px 10px}.carrier-status-card>details>summary,.carrier-status-row{gap:5px}.carrier-readings strong{font-size:11px}.carrier-readings small{font-size:10px}.carrier-title{font-size:12px}}.home-traffic thead th{padding:3px 3px 8px;vertical-align:middle;white-space:nowrap}.home-traffic .traffic-caption{display:none}.home-traffic{padding-bottom:10px}.user-carriers{display:grid;gap:4px;margin-top:8px}.user-carrier-row{display:grid;grid-template-columns:30px minmax(0,1fr) max-content;gap:5px;align-items:baseline;line-height:1.2}.user-carrier-row .carrier-tag,.user-carrier-row .carrier-signal{margin:0;font-size:11px;line-height:1.22}.user-carrier-row .carrier-tag{white-space:nowrap}.user-carrier-row .carrier-signal{overflow-wrap:normal}.user-carrier-row strong{font-size:12px;font-weight:600;white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}.user-carrier-row .carrier-signal.good{font-weight:550}.user-carrier-row .carrier-signal.session-on:before{width:5px;height:5px;margin-right:4px}.user .username{min-width:0;flex:1}.user>details>summary{align-items:center}.user-carriers .carrier-signal:empty{display:none}.user-carrier-row strong{grid-column:3}@media(max-width:360px){.user-carrier-row{grid-template-columns:26px minmax(0,1fr) max-content;gap:4px}.user-carrier-row .carrier-tag,.user-carrier-row .carrier-signal{font-size:10px}.user-carrier-row strong{font-size:11px}}/* Shared Flow visual language: neutral surfaces, subtle purple accents, rounded controls. */:root{--page:#171717;--surface:#212121;--tile:#292929;--edge:#ffffff13;--ink:#f7f7f7;--muted:#aaa;--control-bg:#292929;--control-edge:#ffffff1a;--nav:#212121;--nav-glass:rgba(34,34,34,.86)}:root[data-theme=light]{--page:#fcfcfc;--surface:#ffffff;--tile:#f2f2f2;--edge:#00000012;--ink:#131313;--muted:#6b6b6b;--control-bg:#f2f2f2;--control-edge:#00000018;--nav:#fff;--nav-glass:rgba(255,255,255,.86)}@media(prefers-color-scheme:light){:root:not([data-theme]){--page:#fcfcfc;--surface:#ffffff;--tile:#f2f2f2;--edge:#00000012;--ink:#131313;--muted:#6b6b6b;--control-bg:#f2f2f2;--control-edge:#00000018;--nav:#fff;--nav-glass:rgba(255,255,255,.86)}}section,#home .tile{border-radius:20px}.brand{border-radius:50%;background:none;box-shadow:none}.ui-icon{stroke-width:1.85}nav{border-radius:28px}nav a[aria-current]{border-radius:22px}header h1{font-weight:620;letter-spacing:-.018em}#home [data-live=state].good,#home [data-live=ktalk_state].good{font-size:clamp(16px,4.2vw,22px);white-space:nowrap;line-height:1.2}/* Sales Flow v4 dock geometry: four icon-only accessible targets in one centred pill. */:root{color-scheme:light}body{padding-top:calc(8px + env(safe-area-inset-top,0px))}main{padding-bottom:calc(90px + env(safe-area-inset-bottom,0px))}#dock{z-index:5;pointer-events:none;position:fixed;inset:auto 0 0;padding:28px max(16px,env(safe-area-inset-right,0px)) calc(12px + env(safe-area-inset-bottom,0px)) max(16px,env(safe-area-inset-left,0px));background:linear-gradient(transparent,var(--page));background:linear-gradient(transparent,color-mix(in srgb,var(--page) 67%,transparent) 46%,var(--page) 94%)}#dock .manager-nav{pointer-events:auto;position:relative;inset:auto;transform:none;margin:auto;width:min(100%,316px);isolation:isolate;border:0;border-radius:32px;padding:4px 6px;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:0;background:var(--surface);backdrop-filter:none;-webkit-backdrop-filter:none;box-shadow:0 2px 6px #0000000a}#dock .nav-selection{position:absolute;z-index:-1;left:6px;top:6px;bottom:6px;width:calc((100% - 12px)/5);transition:transform .32s cubic-bezier(.2,.82,.22,1.05);pointer-events:none}#dock .nav-selection:before{content:"";position:absolute;inset:0 3px;border-radius:32px;background:var(--nav-active)}:root[data-active-screen=access] #dock .nav-selection{transform:translateX(100%)}:root[data-active-screen=traffic] #dock .nav-selection{transform:translateX(200%)}:root[data-active-screen=system] #dock .nav-selection{transform:translateX(300%)}:root[data-active-screen=awg] #dock .nav-selection{transform:translateX(400%)}#dock .manager-nav a{min-width:0;min-height:44px;border-radius:24px;color:var(--muted);padding:0;display:grid;place-items:center;align-content:center;transition:color .19s,transform .2s,opacity .18s}#dock .manager-nav a:active{transform:scale(.91)}#dock .manager-nav a .ui-icon{width:22px;height:22px;stroke-width:1.9;margin:0}#dock .manager-nav a[aria-current]{background:none;box-shadow:none;border:0;color:var(--accent)}#dock .manager-nav a[aria-current] .ui-icon{stroke-width:2.18}@media(prefers-reduced-motion:reduce){#dock .nav-selection,#dock .manager-nav a{transition:none}}@media(prefers-reduced-transparency:reduce){#dock .manager-nav{background:var(--surface);backdrop-filter:none;-webkit-backdrop-filter:none}}/* Comfortable safe-area spacing and clean independent carrier/VPS summaries. */body{padding-top:calc(20px + env(safe-area-inset-top,0px))}.screen-title{margin:0 0 12px;font-size:17px;font-weight:650;line-height:1.3}.carrier-stat,.network-stat{padding:14px;margin:10px 0}.stats-head{display:flex;align-items:baseline;justify-content:space-between;gap:8px;margin-bottom:8px}.stats-head h2{margin:0;font-size:17px;font-weight:650;line-height:1.25}.stats-head>small{font-size:12px;white-space:nowrap;line-height:1.2}.stats-grid{display:grid;gap:10px;align-items:start}.stats-grid.two{grid-template-columns:repeat(2,minmax(0,1fr));padding:5px 0 9px}.stats-grid.three{grid-template-columns:repeat(3,minmax(0,1fr));padding:4px 0 7px}.stats-metric{min-width:0}.stats-metric+.stats-metric{border-left:1px solid var(--edge);padding-left:10px}.stats-metric small{display:block;font-size:11px;font-weight:400;line-height:1.3;min-height:14px}.stats-metric strong{display:block;margin-top:5px;font-size:clamp(15px,4.2vw,20px);line-height:1.2;font-weight:650;letter-spacing:-.025em;font-variant-numeric:tabular-nums;white-space:nowrap}.stats-grid.three .stats-metric strong{font-size:clamp(12px,3.8vw,17px)}.compact-history{border-top:1px solid var(--edge);padding-top:12px;margin-top:3px}.compact-history h3{margin:0 0 6px;font-size:14px;font-weight:600;line-height:1.25}.history-fold{margin-top:5px;border-top:1px solid var(--edge)}.history-fold>summary,.network-compact .budget>summary{min-height:44px;padding:7px 0;gap:8px;color:var(--ink);font-size:13px;font-weight:550;line-height:1.3}.history-fold>summary span,.network-compact .budget>summary span{flex:1}.history-fold>summary small,.network-compact .budget>summary small{font-size:11px;font-weight:400}.history-fold[open] .history-bars{margin:4px 0 9px}.history-fold>small,.history-fold>p{font-size:11px;line-height:1.4}.history-fold>p{margin:6px 0 4px}.network-compact .screen-info{margin-top:8px;border-top:1px solid var(--edge)}.network-compact .budget{margin-top:6px;padding-top:0;border-top:1px solid var(--edge)}.network-compact .budget .metrics{margin-bottom:8px}.network-compact .budget .metrics .tile{padding:7px}.network-compact .budget .metrics .tile strong{overflow-wrap:anywhere;white-space:normal}@media(max-width:360px){.carrier-stat,.network-stat{padding:12px}.stats-grid{gap:7px}.stats-metric+.stats-metric{padding-left:7px}.stats-grid.three .stats-metric strong{font-size:12px}.stats-metric small{font-size:10px}}/* Exact Android Obhodus lime accents; dark ink for saturated controls, readable green on white. */:root[data-theme=light]{--accent:#385a12;--primary:#D7FF3E;--primary-ink:#24320f;--soft:#eef7d9;--soft-ink:#385a12;--nav-active:#ECECEC;--track:#e8eddc;--bar:#5c821c;--focus:#385a12;--lime-state:#35651d}.home-payment:not(.payment-soon){background:#D7FF3E;color:#24320f;border:0;box-shadow:none}.home-payment:not(.payment-soon) .home-payment-link{background:#C6E63A;color:#24320f;border:0}#dock .manager-nav a[aria-current]{color:#131313}#home [data-live=state].good,#home [data-live=ktalk_state].good{color:#558017}.quick-copy .copy,.quick-copy .copy:hover,.quick-copy .copy:active,.quick-copy .copy:focus-visible{background:var(--tile);color:#555}.quick-copy .copy:focus-visible{outline-color:#555}main button[name=action]{background:var(--tile);color:var(--ink);border-color:var(--edge)}main button[value=create_bundle]{background:var(--primary);color:var(--primary-ink);border-color:transparent}main button[value=delete]{background:var(--danger-bg);color:var(--danger-ink)}/* One seven-day chart, same scale, separated carrier labels. */.shared-history{padding:14px}.shared-history .stats-head{margin-bottom:9px}.chart-legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--ink);margin:0 0 12px}.chart-legend span{display:flex;align-items:center;gap:5px}.chart-legend i{width:12px;height:7px;display:block;border-radius:4px}.mts-series{background:#C6E63A}.ktalk-series{background:#E4F4AE}.shared-day-row{display:grid;grid-template-columns:42px minmax(0,1fr);align-items:center;gap:8px;padding:5px 0;border-top:1px solid var(--edge)}.shared-day-row .chart-day{font-size:12px;font-variant-numeric:tabular-nums;color:var(--muted)}.chart-series{display:grid;gap:3px;min-width:0}.chart-series-row{display:grid;grid-template-columns:minmax(0,1fr) 68px;gap:7px;align-items:center;min-height:15px}.chart-series-row small{text-align:right;font-size:11px;line-height:1.2;font-variant-numeric:tabular-nums;white-space:nowrap;color:var(--muted)}.chart-track{height:6px;border-radius:6px;background:#ededed;overflow:hidden}.chart-track i{height:100%;display:block;border-radius:6px}.chart-note{display:block;color:var(--muted);font-size:11px;margin:9px 0 3px}.chart-info{margin-top:5px}.chart-info summary{font-size:12px}@media(max-width:360px){.shared-history{padding:12px 10px}.shared-day-row{grid-template-columns:35px minmax(0,1fr);gap:5px}.chart-series-row{grid-template-columns:minmax(0,1fr) 60px;gap:5px}.chart-legend{gap:9px}}/* Compact home: independent recent activity, paired room availability. */#home .home-activity,#home .home-availability{min-width:0;margin:0;padding:12px 13px;border:1px solid var(--edge);background:var(--surface);border-radius:16px}.home-activity>small{font-size:12px;line-height:1.2;color:var(--muted);display:block;margin-bottom:6px}.home-activity-row,.home-availability-row{display:flex;align-items:center;justify-content:space-between;gap:6px;min-width:0}.home-activity-row{font-size:12px;line-height:1.3}.home-activity-row+.home-activity-row{margin-top:5px}.home-activity-row>span{color:var(--muted)}.home-activity-row>strong{font-size:15px;line-height:1.2;font-variant-numeric:tabular-nums}.home-availability{grid-column:1/-1}.home-availability-row{min-height:27px;font-size:14px}.home-availability-row+.home-availability-row{border-top:1px solid var(--edge);padding-top:5px;margin-top:3px}.home-availability-row>span{font-weight:550;color:var(--ink)}#home .home-availability [data-live]{font-size:clamp(15px,4.2vw,17px);margin:0;text-align:right;line-height:1.25}#home .home-availability [data-live]:not(.good){font-size:clamp(12px,3.8vw,15px);white-space:normal;overflow-wrap:anywhere}@media(max-width:360px){#home .home-activity,#home .home-availability{padding:10px}.home-activity>small{font-size:11px}}.home-payment .home-payment-link{flex:0 0 44px;width:44px;height:40px;padding:0;display:grid;place-items:center;border-radius:12px}.home-payment-link .payment-chevron{display:block;width:24px;height:24px}/* Primary Add User action; neutral copy controls stay separate. */.create-user{padding:0;border:0;background:var(--surface);border-radius:16px}.create-user>details>summary{box-sizing:border-box;min-height:50px;padding:8px 14px;border-radius:16px;background:var(--primary);color:var(--primary-ink);font-weight:620}.create-user>details[open]>summary{border-radius:16px 16px 0 0}.create-user>details[open]>form{padding:12px 14px}/* Unified card grid: distinct neutral surfaces without visible outer borders. */:root[data-theme=light]{--page:#f6f6f6;--card-inline:clamp(12px,3.6vw,14px)}main section,main .metrics .tile,#home .tile,#home .home-activity,#home .home-availability{border-color:transparent;box-shadow:none}main>div[data-screen]>section:not(.create-user),#home .tile,#home .home-activity,#home .home-availability{padding-inline:var(--card-inline)}.create-user>details>summary,.create-user>details[open]>form{padding-inline:var(--card-inline)}main .home-payment{padding-inline:var(--card-inline)}.user>details>summary>.username{flex:1;min-width:0;width:100%}/* 1.3.19: larger background-free payment chevron; high-contrast large lime status. */.home-payment:not(.payment-soon) .home-payment-link{background:none;color:#5f7c15}.home-payment.payment-soon .home-payment-link{background:none}.home-payment-link .payment-chevron{width:36px;height:36px}#home .home-availability [data-live].good{color:#6fa000;font-size:20px;font-weight:700;line-height:1.2}.carrier-status-card [data-live=state].good,.carrier-status-card [data-live=ktalk_state].good{color:#558017}/* One vertical grouped chart with seven shared days and one real-value selection. */.chart-vertical{display:grid;grid-template-columns:45px minmax(0,1fr);gap:5px;align-items:start;--chart-plot:112px}.chart-y-axis{height:var(--chart-plot);display:flex;flex-direction:column;justify-content:space-between;align-items:flex-end;text-align:right;font-size:10px;font-variant-numeric:tabular-nums;color:var(--muted);padding:0 2px 0 0}.chart-y-axis small{font-size:10px;line-height:1;white-space:nowrap;min-height:10px}.shared-history-bars{position:relative;display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:2px;min-width:0}.shared-history-bars::before{content:"";position:absolute;inset:0 0 auto;height:var(--chart-plot);border-top:1px solid var(--edge);border-bottom:1px solid var(--edge);background:linear-gradient(to bottom,transparent calc(50% - .5px),var(--edge) calc(50% - .5px),var(--edge) calc(50% + .5px),transparent calc(50% + .5px));pointer-events:none;box-sizing:border-box}.shared-history .shared-day-row{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:var(--chart-plot) 23px;justify-items:stretch;gap:0;position:relative;min-width:0;min-height:0;padding:0;border:0;border-radius:7px;background:transparent;color:var(--muted);font:inherit;text-align:center}.shared-history .chart-series{display:flex;align-items:flex-end;justify-content:center;gap:3px;height:var(--chart-plot);min-width:0}.shared-history .chart-series-row{display:flex;align-items:flex-end;justify-content:center;width:clamp(7px,2.4vw,14px);height:100%;gap:0;min-height:0}.shared-history .chart-track{display:flex;align-items:flex-end;justify-content:center;box-sizing:border-box;width:100%;height:100%;border-radius:0;background:transparent;overflow:visible}.shared-history .chart-track i{display:block;width:100%;height:0;border-radius:4px 4px 0 0}.shared-history .chart-track i[data-kind=positive]{min-height:1px}.shared-history .chart-track i[data-kind=missing]{height:0!important;width:7px;border-radius:0;border-top:1px dashed #aaa;background:none}.shared-history .chart-track i[data-kind=zero]{height:3px!important;width:3px;border-radius:50%}.shared-history .chart-day{display:block;text-align:center;font-size:10px;line-height:23px;white-space:nowrap;letter-spacing:-.03em}.shared-history .shared-day-row[aria-pressed=true] .chart-day{font-weight:700;color:var(--ink)}.shared-history .shared-day-row:focus-visible{outline:2px solid var(--focus);outline-offset:1px}.chart-selected{display:grid;grid-template-columns:37px minmax(0,1fr) minmax(0,1fr);align-items:center;gap:8px;margin:6px 0 2px;padding:8px 10px;background:var(--tile);border-radius:10px;min-height:42px}.chart-selected>span{display:flex;align-items:baseline;justify-content:space-between;gap:5px;min-width:0}.chart-selected small{font-size:11px;color:var(--muted)}.chart-selected strong{font-size:12px;line-height:1.2;color:var(--ink);font-variant-numeric:tabular-nums;white-space:nowrap}.chart-selected>span+span{border-left:1px solid var(--edge);padding-left:8px}@media(max-width:360px){.chart-vertical{grid-template-columns:35px minmax(0,1fr);gap:3px;--chart-plot:100px}.chart-y-axis small{font-size:9px}.shared-history-bars{gap:1px}.shared-history .chart-series{gap:2px}.shared-history .chart-day{font-size:9px}.chart-selected{gap:5px;padding:7px 6px;grid-template-columns:30px minmax(0,1fr) minmax(0,1fr)}.chart-selected>span{flex-direction:column;align-items:flex-start;gap:2px}.chart-selected>span+span{padding-left:5px}}/* 1.3.19: even breathing room above every screen, softened payment arrow, centered primary action. */body{padding-top:calc(28px + env(safe-area-inset-top,0px))}.home-payment:not(.payment-soon) .home-payment-link{color:#818f56}#home .home-availability [data-live].good{color:#7ea100;font-size:19px;font-weight:700;line-height:1.2}.create-user>details>summary{display:flex;align-items:center;justify-content:center;gap:0;color:#3d591c}.create-user>details>summary span{text-align:center;width:100%;min-width:0}/* The selected date is already on X; retain it only for assistive technology. */.chart-selected{display:flex;justify-content:center;align-items:center;gap:clamp(16px,5vw,24px);padding:9px 10px}.chart-selected>span{display:inline-flex;flex-direction:row;align-items:baseline;justify-content:flex-start;gap:6px;min-width:0;white-space:nowrap}.chart-selected>span+span{border-left:0;padding-left:0}@media(max-width:360px){.chart-selected{gap:12px;padding:8px 7px}.chart-selected>span{flex-direction:row;gap:5px}}/* One truthful key status, one existing MTS resync action, separate room availability. */.carrier-status-card>.carrier-status-row{min-height:32px;padding:7px 0}.carrier-status-card>.carrier-status-row:first-child{border-top:0}.carrier-status-card .sync-result{border-top:1px solid var(--edge);text-align:center;padding:9px 0 7px;font-size:12px;line-height:1.3}.sync-result strong{font-weight:550;overflow-wrap:anywhere}.sync-action form{display:block;margin:0 0 8px}.sync-action button{width:100%;min-height:44px;border:0;border-radius:11px;background:var(--tile);color:var(--ink);font-size:13px;font-weight:550}/* Same compact availability typography on Home and Access. */:root[data-theme=light]{--availability-size:12px;--availability-weight:600;--availability-line:1.2}@media(max-width:360px){:root[data-theme=light]{--availability-size:11px}}#home .home-availability [data-live].good,.carrier-status-card .carrier-readings strong{font-size:var(--availability-size);font-weight:var(--availability-weight);line-height:var(--availability-line)}#home .home-availability [data-live].good{color:#598200}/* Consistent inset actions, no divider clutter. The sync and user actions remain separate semantic cards. */.carrier-status-card>.carrier-status-row,.carrier-status-card .sync-result{border-top:0}.carrier-status-card .sync-result{padding:5px 0 7px}.carrier-status-card .sync-result[hidden],#sync-feedback[hidden]{display:none!important}.sync-action form{margin:0 0 4px}.sync-action button,.create-user>details>summary{min-height:44px;border-radius:11px;font-size:13px;font-weight:600;box-sizing:border-box}.create-user{padding:8px var(--card-inline);background:var(--surface);border:1px solid transparent}.create-user>details[open]>summary{border-radius:11px}.create-user>details[open]>form{padding:10px 0 2px}.sync-explain{margin:0 0 4px}.sync-explain>summary{font-size:11px;min-height:32px;padding:4px 0;color:var(--muted);font-weight:500}.sync-explain>p{font-size:12px;line-height:1.35;margin:5px 0;overflow-wrap:anywhere}#sync-feedback{display:block;text-align:center;padding:5px 0 3px;font-size:12px;font-weight:550;line-height:1.3}.home-payment-link .payment-chevron{opacity:.5}#home .home-availability-row+.home-availability-row{border-top:0}/* Stable edge-to-edge dock geometry. Keep dynamic insets out of padding. */:root[data-theme=light]{background:var(--page);color-scheme:light;--dock-safe-max:env(safe-area-max-inset-bottom,env(safe-area-inset-bottom,0px));scroll-padding-bottom:calc(90px + var(--dock-safe-max))}#dock{position:fixed;inset:auto 0 0;bottom:calc(env(safe-area-inset-bottom,0px) - var(--dock-safe-max));padding-bottom:calc(12px + var(--dock-safe-max))}main{padding-bottom:calc(90px + var(--dock-safe-max))}:root{overscroll-behavior-y:auto}body,main{touch-action:pan-y pinch-zoom}:root[data-active-screen=home][data-home-fits=yes] body{min-height:calc(100dvh + 1px);padding-bottom:0}:root[data-active-screen=home][data-home-fits=yes] main{padding-bottom:0}:root[data-swipe-active],:root[data-swipe-active] body,:root[data-swipe-active] main{overflow-x:clip}main>div[data-swipe-preview]{position:fixed;z-index:3;overflow:hidden;pointer-events:none;background:var(--page);margin:0;box-sizing:border-box;box-shadow:none}main>div[data-swipe-preview]::after{content:"";position:absolute;top:0;bottom:0;width:32px;pointer-events:none}main>div[data-swipe-preview=next]::after{left:0;background:linear-gradient(90deg,color-mix(in srgb,var(--page) 42%,transparent),transparent)}main>div[data-swipe-preview=prev]::after{right:0;background:linear-gradient(270deg,color-mix(in srgb,var(--page) 42%,transparent),transparent)}main>div[data-swipe-moving]{will-change:transform}main>div[data-swipe-preview]{will-change:transform,opacity}@supports ((backdrop-filter:blur(8px)) or (-webkit-backdrop-filter:blur(8px))){#dock .manager-nav{background:rgba(255,255,255,.86);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}}@media(prefers-reduced-transparency:reduce){#dock .manager-nav{background:var(--surface);backdrop-filter:none;-webkit-backdrop-filter:none;box-shadow:none}}/* FLOW_CORE_CARD_START */.flow-core{background:#fff;border:0;border-radius:16px;padding:12px;margin:10px 0;display:grid;gap:8px}.flow-core-head,.flow-core-address{display:flex;align-items:center;justify-content:space-between;gap:8px}.flow-core-title{font-size:15px;font-weight:650;color:#131313;letter-spacing:-.02em}.flow-core-title small{font-size:11px;font-weight:500;white-space:nowrap;margin-left:4px}.flow-core-status{flex:none;font-size:11px;font-weight:600;background:#f0f0f0;color:#626262;border-radius:8px;padding:5px 7px}.flow-core-status[data-state=good]{background:#e8f7cf;color:#42630d}.flow-core-status[data-state=warn]{background:#fff1cf;color:#785200}.flow-core-address strong{font-size:19px;font-weight:650;letter-spacing:-.025em;font-variant-numeric:tabular-nums}.flow-core-address small{font-size:11px;overflow-wrap:anywhere;min-width:0;text-align:right}.flow-core-actions{display:grid;grid-template-columns:1fr 1fr;gap:8px}.flow-core-actions a,.flow-core-actions button{display:flex;align-items:center;justify-content:center;gap:5px;color:#131313;background:#f1f1f1;border:0;border-radius:10px;min-height:44px;font:600 13px system-ui;text-decoration:none;padding:6px;white-space:nowrap}.flow-core-actions button:disabled{opacity:.55}.flow-core-detail,#flow-core-detail{font-size:11px;line-height:1.35;color:#656565}/* FLOW_CORE_CARD_END */'+awg_panel.CSS+paired_panel.CSS+'</style><main>'+s+'</main><script nonce="'+e(nonce,quote=True)+'">/* COPY_CONTROLLER_START */document.querySelectorAll(".copy").forEach(b=>b.addEventListener("click",async()=>{if(b.disabled)return;const p=b.parentElement;const i=p.querySelector("input");const t=p.querySelector(".copy-status");const csrf=document.querySelector("#create-carrier input[name=csrf]");b.disabled=true;i.value="";i.hidden=true;const result=fetch("/",{method:"POST",headers:{"Accept":"application/json","Content-Type":"application/x-www-form-urlencoded"},body:new URLSearchParams({action:"copy_bundle",id:b.dataset.copyId,csrf:csrf.value}),credentials:"same-origin",cache:"no-store"}).then(async r=>{if(!r.ok)throw Error("HTTP");const d=await r.json();if(typeof d.uri!=="string"||!d.uri.startsWith("olcrtc-bundle://v1?"))throw Error("URI");return d.uri});let clip=null;try{if(navigator.clipboard?.write&&typeof ClipboardItem!=="undefined")clip=navigator.clipboard.write([new ClipboardItem({"text/plain":result.then(v=>new Blob([v],{type:"text/plain"}))})]).then(()=>true,()=>false)}catch(err){}try{const uri=await result;i.value=uri;let ok=false;if(clip)ok=await clip;else{try{await navigator.clipboard.writeText(uri);ok=true}catch(err){}}if(ok){i.value="";i.hidden=true;t.textContent="Ключ скопирован"}else{i.hidden=false;i.focus();i.select();t.textContent="Выделено — скопируйте вручную"}}catch(e){t.textContent="Ключ недоступен. Проверьте подключение."}finally{b.disabled=false}}));/* COPY_CONTROLLER_END *//* CREATE_CONTROLLER_START */const cf=document.getElementById("create-carrier");if(cf){const ct=document.getElementById("create-copy-status"),ci=document.getElementById("create-copy-fallback"),cb=document.getElementById("create-copy-again"),buttons=Array.from(cf.querySelectorAll("button[name=action]")),enabled=buttons.map(b=>!b.disabled);let busy=false,created=false;const finish=()=>{ct.textContent="Ключ создан · ссылка скопирована";ci.hidden=true;cb.hidden=true;setTimeout(()=>{location.replace("/?created="+Date.now()+"#access")},900)};cb.addEventListener("click",async()=>{try{await navigator.clipboard.writeText(ci.value);finish()}catch(e){ci.hidden=false;ci.focus();ci.select();ct.textContent="Ключ создан · скопируйте вручную"}});cf.addEventListener("submit",async e=>{const b=e.submitter;if(!b||!buttons.includes(b))return;e.preventDefault();if(busy||created)return;busy=true;buttons.forEach(x=>x.disabled=true);ct.textContent="Создаём ключ…";const body=new URLSearchParams(new FormData(cf));body.set("action",b.value);const result=fetch("/",{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json","Content-Type":"application/x-www-form-urlencoded"},body}).then(async r=>{const d=await r.json();if(!r.ok||typeof d.uri!=="string"||!d.uri.startsWith("olcrtc-bundle://v1?"))throw Error(d.error||"Создание не подтверждено");return d.uri});let clip=null;try{if(navigator.clipboard?.write&&typeof ClipboardItem!=="undefined")clip=navigator.clipboard.write([new ClipboardItem({"text/plain":result.then(v=>new Blob([v],{type:"text/plain"}))})]).then(()=>true,()=>false)}catch(err){}try{const uri=await result;created=true;ci.value=uri;let ok=false;if(clip)ok=await clip;else{try{await navigator.clipboard.writeText(uri);ok=true}catch(err){}}if(ok)finish();else{ct.textContent="Ключ создан · скопируйте ссылку";ci.hidden=false;ci.focus();ci.select();cb.hidden=false}}catch(err){ct.textContent="Создание не подтверждено. Проверьте синхронизацию и список пользователей.";buttons.forEach((x,i)=>x.disabled=!enabled[i])}finally{busy=false}})}/* CREATE_CONTROLLER_END *//* SYNC_UI_START */const syncWrap=document.querySelector(".sync-action");if(syncWrap){const form=syncWrap.querySelector("form"),feedback=syncWrap.querySelector("#sync-feedback"),flashKey="obhodus-manager-sync-flash";const showSync=(label,tone)=>{if(!feedback)return;feedback.textContent=label;feedback.className=tone;feedback.hidden=false;setTimeout(()=>{feedback.hidden=true},4500)};try{const flash=JSON.parse(sessionStorage.getItem(flashKey)||"null");sessionStorage.removeItem(flashKey);if(flash&&Date.now()-flash.time>=0&&Date.now()-flash.time<30000){if(flash.ok&&syncWrap.dataset.mtsConfirmed==="true")showSync("Ключи МТС синхронизированы","good");else showSync("Синхронизация не подтверждена","warn")}}catch(err){}if(form)form.addEventListener("submit",async e=>{e.preventDefault();const button=form.querySelector("button[value=sync]");if(!button||button.disabled)return;button.disabled=true;const original=button.textContent;button.textContent="Синхронизация…";try{const body=new URLSearchParams(new FormData(form));body.set("action","sync");const response=await fetch("/",{method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded"},body,credentials:"same-origin",cache:"no-store",redirect:"follow"});const success=response.ok&&response.redirected;try{sessionStorage.setItem(flashKey,JSON.stringify({ok:success,time:Date.now()}));location.replace("/?synced="+Date.now()+"#access")}catch(err){showSync(success?"Ключи МТС синхронизированы":"Синхронизация не подтверждена",success?"good":"warn");setTimeout(()=>location.replace("/?synced="+Date.now()+"#access"),1000)}}catch(err){showSync("Результат не подтверждён. Обновите страницу.","warn");button.disabled=false;button.textContent=original}})}/* SYNC_UI_END */document.querySelectorAll("button[value=delete],button[value=rotate],button[value=block]").forEach(b=>b.addEventListener("click",e=>{if(!confirm("Подтвердить изменение доступа?"))e.preventDefault()}));document.querySelectorAll("form").forEach(f=>f.addEventListener("submit",e=>{if(e.defaultPrevented||f.dataset.managedSubmit==="true")return;const b=e.submitter;if(!b||!b.name)return;if(b.value==="renew_billing"&&!confirm("Оплата уже выполнена? Перенести срок до "+b.dataset.renewTo+"?")){e.preventDefault();return}const h=document.createElement("input");h.type="hidden";h.name=b.name;h.value=b.value;f.appendChild(h);b.disabled=true;b.textContent="Выполняется…"}));/* CHART_CONTROLLER_START */function updateChartSelection(){const chart=document.querySelector(".shared-history");if(!chart)return;const chosen=chart.querySelector("[data-chart-day][aria-pressed=true]");if(!chosen)return;const i=chosen.dataset.chartDay;for(const [target,key] of [["day","hist_day"],["mts","hist_bytes"],["ktalk","ktalk_hist_bytes"]]){const source=chosen.querySelector("[data-live="+key+i+"]"),output=chart.querySelector("[data-chart-selected="+target+"]");if(source&&output&&output.textContent!==source.textContent)output.textContent=source.textContent}}document.querySelectorAll("[data-chart-day]").forEach(b=>b.addEventListener("click",()=>{const chart=b.closest(".shared-history");chart.querySelectorAll("[data-chart-day]").forEach(n=>n.setAttribute("aria-pressed",n===b?"true":"false"));updateChartSelection()}));/* CHART_CONTROLLER_END *//* VIEWPORT_CONTROLLER_START */let homeFitFrame=0;function measureHomeFit(){const root=document.documentElement,home=document.querySelector("main > div[data-screen=home]"),dockNav=document.querySelector("#dock .manager-nav");if(root.dataset.activeScreen!=="home"||!home||home.hidden||!dockNav){delete root.dataset.homeFits;return}const vv=window.visualViewport;if(vv&&Math.abs(vv.scale-1)>=.01){delete root.dataset.homeFits;return}if(contentGesture?.axis==="horizontal"||swipeMotion)return;const scrollY=window.scrollY||0,last=home.lastElementChild,homeBottom=Math.max(home.getBoundingClientRect().bottom,last?last.getBoundingClientRect().bottom:0)+scrollY,dockRect=dockNav.getBoundingClientRect(),visibleBottom=vv?vv.offsetTop+vv.height:window.innerHeight,limit=Math.min(dockRect.top,visibleBottom-dockRect.height-12);const fits=homeBottom<=limit-6;root.dataset.homeFits=fits?"yes":"no"}function scheduleHomeFit(){if(homeFitFrame)cancelAnimationFrame(homeFitFrame);homeFitFrame=requestAnimationFrame(()=>{homeFitFrame=0;measureHomeFit()})}window.addEventListener("resize",scheduleHomeFit);if(window.visualViewport)window.visualViewport.addEventListener("resize",scheduleHomeFit);if(typeof ResizeObserver==="function"){const observer=new ResizeObserver(scheduleHomeFit);const home=document.querySelector("main > div[data-screen=home]"),dockNav=document.querySelector("#dock .manager-nav");if(home)observer.observe(home);if(dockNav)observer.observe(dockNav)}/* VIEWPORT_CONTROLLER_END *//* CONTENT_SWIPE_START */let contentGesture=null,swipeMotion=null,lastSwipeEnd=-1000;const swipeReducedMotion=matchMedia("(prefers-reduced-motion: reduce)");const screenNode=name=>document.querySelector("main > div[data-screen="+name+"]");function swipeControl(target){return target&&target.closest?target.closest("input,textarea,select,[contenteditable],[role=slider],nav,#dock"):null}function hasHorizontalScroll(target){for(let n=target;n&&n!==document.body;n=n.parentElement){if(n.scrollWidth>n.clientWidth+2&&["auto","scroll"].includes(getComputedStyle(n).overflowX))return true}return false}function canContentSwipe(target){const active=document.activeElement;return target&&target.closest&&(target.closest("main")||target===document.body||target===document.documentElement)&&!swipeControl(target)&&!(active&&active.matches&&active.matches("input,textarea,select,[contenteditable]"))&&!document.querySelector("dialog[open]")&&!hasHorizontalScroll(target)&&!(window.getSelection&&window.getSelection()?.type==="Range")}function resetSwipe(g){if(!g)return;if(g.frame){cancelAnimationFrame(g.frame);g.frame=0}for(const anim of g.animations||[])anim.cancel();if(g.current){g.current.style.removeProperty("transform");delete g.current.dataset.swipeMoving}if(g.preview){for(const p of ["transform","left","top","width","height","opacity","filter"])g.preview.style.removeProperty(p);delete g.preview.dataset.swipePreview;delete g.preview.dataset.swipeMoving;g.preview.hidden=true;g.preview.inert=false}delete document.documentElement.dataset.swipeActive;if(swipeMotion===g)swipeMotion=null;if(contentGesture===g)contentGesture=null;if(typeof scheduleHomeFit==="function")scheduleHomeFit();if(typeof flushDeferredLive==="function")flushDeferredLive()}function abortSwipe(){resetSwipe(contentGesture);resetSwipe(swipeMotion)}function updateSwipe(g,dx){const i=screenNames.indexOf(g.name),next=i+(dx<0?1:-1),valid=next>=0&&next<screenNames.length;if(g.preview&&(!valid||g.preview.dataset.screen!==screenNames[next])){g.preview.style.removeProperty("transform");for(const p of ["left","top","width","height","opacity","filter"])g.preview.style.removeProperty(p);delete g.preview.dataset.swipePreview;delete g.preview.dataset.swipeMoving;g.preview.hidden=true;g.preview.inert=false;g.preview=null}if(valid&&!g.preview){g.preview=screenNode(screenNames[next]);g.preview.hidden=false;g.preview.inert=true;g.preview.dataset.swipePreview=dx<0?"next":"prev";g.preview.dataset.swipeMoving="yes";Object.assign(g.preview.style,{left:g.left+"px",top:g.top+"px",width:g.pageWidth+"px",height:Math.max(1,innerHeight-g.top)+"px"})}g.dx=dx;g.shift=valid?Math.max(-g.width,Math.min(g.width,dx)):Math.sign(dx)*Math.min(32,Math.abs(dx)*.18);g.offset=dx<0?g.width:-g.width;g.current.style.transform="translateX("+g.shift+"px)";if(g.preview){const progress=Math.min(1,Math.abs(g.shift)/g.width),reduce=swipeReducedMotion.matches;g.preview.style.transform="translateX("+(g.offset+g.shift)+"px)";g.preview.style.opacity=reduce?"1":String(progress)}}function queueSwipe(g,dx){g.pendingDx=dx;if(!g.frame)g.frame=requestAnimationFrame(()=>{g.frame=0;if(contentGesture===g&&g.axis==="horizontal")updateSwipe(g,g.pendingDx)})}function flushSwipe(g,dx){if(g.frame){cancelAnimationFrame(g.frame);g.frame=0}updateSwipe(g,dx)}function settleSwipe(g,commit){contentGesture=null;lastSwipeEnd=performance.now();swipeMotion=g;const destination=commit&&g.preview?g.preview.dataset.screen:null,goal=destination?-g.offset:0,finish=()=>{if(swipeMotion!==g)return;resetSwipe(g);if(destination)activateScreen(destination)};if(swipeReducedMotion.matches||!g.current.animate){finish();return}const opts={duration:Math.min(240,Math.max(115,Math.abs(goal-g.shift)*.65)),easing:"cubic-bezier(.2,.8,.2,1)",fill:"forwards"},anim=(n,from,to)=>n.animate([{transform:"translateX("+from+"px)"},{transform:"translateX("+to+"px)"}],opts);g.animations=[anim(g.current,g.shift,goal)];if(g.preview)g.animations.push(g.preview.animate([{transform:"translateX("+(g.offset+g.shift)+"px)",opacity:g.preview.style.opacity},{transform:"translateX("+(g.offset+goal)+"px)",opacity:destination?1:0}],opts));Promise.all(g.animations.map(a=>a.finished)).then(finish,()=>{})}document.addEventListener("touchstart",e=>{abortSwipe();if(e.touches.length!==1)return;lastSwipeEnd=-1000;const t=e.touches[0],vv=window.visualViewport,dock=document.querySelector("#dock .manager-nav")?.getBoundingClientRect();if(dock&&t.clientY>=dock.top&&t.clientX>=dock.left&&t.clientX<=dock.right)return;if(t.clientX<24||t.clientX>innerWidth-24||t.clientY>innerHeight-24||vv&&Math.abs(vv.scale-1)>=.01||!canContentSwipe(e.target))return;const name=document.documentElement.dataset.activeScreen,current=screenNode(name);if(!current)return;const r=current.getBoundingClientRect();contentGesture={id:t.identifier,x:t.clientX,y:t.clientY,dx:0,axis:null,name,current,width:innerWidth,left:r.left,top:Math.max(0,r.top+scrollY),pageWidth:r.width,started:performance.now()}},{passive:true});document.addEventListener("touchmove",e=>{const g=contentGesture;if(!g)return;const vv=window.visualViewport;if(e.touches.length!==1||vv&&Math.abs(vv.scale-1)>=.01){abortSwipe();return}const t=Array.from(e.touches).find(v=>v.identifier===g.id);if(!t){abortSwipe();return}const dx=t.clientX-g.x,dy=t.clientY-g.y,ax=Math.abs(dx),ay=Math.abs(dy);if(!g.axis){if(ay>=9&&ay>ax*1.12){abortSwipe();return}if(ax<9||ax<ay*1.12)return;g.axis="horizontal";g.current.dataset.swipeMoving="yes";document.documentElement.dataset.swipeActive="yes"}if(e.cancelable)e.preventDefault();queueSwipe(g,dx)},{passive:false});document.addEventListener("touchend",e=>{const g=contentGesture;if(!g)return;const t=Array.from(e.changedTouches).find(v=>v.identifier===g.id);if(!t||g.axis!=="horizontal"){abortSwipe();return}if(e.cancelable)e.preventDefault();flushSwipe(g,t.clientX-g.x);const distance=Math.abs(g.dx),speed=distance/Math.max(1,performance.now()-g.started);settleSwipe(g,Boolean(g.preview&&(distance>=g.width*.26||distance>=36&&speed>=.38)))},{passive:false});document.addEventListener("touchcancel",abortSwipe,{passive:true});document.addEventListener("click",e=>{if(performance.now()-lastSwipeEnd<500&&(e.pointerType==="touch"||e.sourceCapabilities?.firesTouchEvents||e.detail>0)){e.preventDefault();e.stopImmediatePropagation()}},true);document.addEventListener("visibilitychange",()=>{if(document.hidden)abortSwipe()});window.addEventListener("resize",abortSwipe);if(window.visualViewport)window.visualViewport.addEventListener("resize",()=>{if(Math.abs(window.visualViewport.scale-1)>=.01)abortSwipe()});/* CONTENT_SWIPE_END *//* NAV_REFRESH_START */const PAGE_SYNC_RENDERED=Date.now();let liveTimer=null,liveBusy=false,lastAttempt=null,liveAbort=null,liveCancelHidden=false,pendingLivePayload=null;const REFRESH_MS=60000;function liveSet(n,k,v){if(n[k]!==v)n[k]=v}function liveText(n,v){liveSet(n,"textContent",v==null?"":String(v))}function renderLivePayload(payload){const status=document.getElementById("live-status");const d=payload.live,h=payload.history,b=payload.billing;if(b){const banner=document.getElementById("payment-alert");liveSet(banner,"hidden",!b.visible);liveText(document.getElementById("payment-alert-text"),b.text);const bs=document.getElementById("billing-status");liveText(bs,b.text);liveSet(bs,"className",b.visible?"warn":"muted");const hp=document.getElementById("home-payment");hp.classList.toggle("payment-soon",b.visible);liveSet(hp,"href",b.url);liveText(document.getElementById("home-payment-text"),b.text.replace("Оплата VPS через ","Через "));liveText(document.getElementById("home-payment-caption"),b.caption);liveSet(banner.querySelector("a"),"href",b.url);document.querySelectorAll("[data-live=billing_due]").forEach(n=>liveText(n,b.date||"—"));const renew=document.getElementById("renew-billing");if(renew){liveSet(renew,"hidden",!b.renew_to);liveSet(renew.querySelector("input[name=id]"),"value",b.due||"");liveSet(renew.querySelector("button").dataset,"renewTo",b.renew_to||"")}}document.querySelectorAll("[data-live]").forEach(n=>{const k=n.dataset.live;if(k&&Object.hasOwn(d.values,k)){if(k==="bundle_sync"){const elapsed=Date.now()-PAGE_SYNC_RENDERED,age=d.sample_age;if(Number.isFinite(age)?age*1000+1000>elapsed:elapsed<90000)return;liveText(n,d.values[k]);liveSet(n,"className",d.values.bundle_sync_tone||"muted");const alert=document.querySelector("[data-sync-alert]");if(alert){liveText(alert,d.values[k]);liveSet(alert,"className",n.className);liveSet(alert.parentElement,"hidden",n.className!=="warn")}return}liveText(n,d.values[k]);if(k==="state")liveSet(n,"className",d.healthy?"good":"warn");else if(k==="ktalk_state")liveSet(n,"className",d.ktalk_healthy?"good":"warn");else if(k==="ktalk_sync")liveSet(n,"className",d.values[k]==="Ключи синхронизированы"?"good":d.values[k]==="Ключи не совпадают"?"warn":"muted");else if(k==="ktalk_sync_short")liveSet(n,"className",d.values[k]==="Ключи подтверждены"?"good":d.values[k]==="Ключи не совпадают"?"warn":"muted")}else if(k&&Object.hasOwn(h.values,k))liveText(n,h.values[k])});document.querySelectorAll("[data-user]").forEach(n=>{liveText(n,Object.hasOwn(d.users,n.dataset.user)?d.users[n.dataset.user]:"—")});document.querySelectorAll("[data-ktalk-user]").forEach(n=>{liveText(n,d.ktalk_users&&Object.hasOwn(d.ktalk_users,n.dataset.ktalkUser)?d.ktalk_users[n.dataset.ktalkUser]:"—")});document.querySelectorAll("[data-history-bar]").forEach(n=>{const i=Number(n.dataset.historyBar),w=h.widths[i],v=h.values["hist_bytes"+i];if(Number.isFinite(w))liveSet(n.style,"height",Math.max(0,Math.min(100,w))+"%");if(typeof v==="string")liveSet(n.dataset,"kind",v==="—"?"missing":v==="0 Б"?"zero":"positive")});document.querySelectorAll("[data-ktalk-history-bar]").forEach(n=>{const i=Number(n.dataset.ktalkHistoryBar),w=h.ktalk_widths?.[i],v=h.values["ktalk_hist_bytes"+i];if(Number.isFinite(w))liveSet(n.style,"height",Math.max(0,Math.min(100,w))+"%");if(typeof v==="string")liveSet(n.dataset,"kind",v==="—"?"missing":v==="0 Б"?"zero":"positive")});if(typeof updateChartSelection==="function")updateChartSelection();document.querySelectorAll("[data-carrier-state]").forEach(n=>{const v=payload.carrier_states?.[n.dataset.kid]?.[n.dataset.carrierState];liveText(n,v?.label||"Онлайн не проверен");liveSet(n,"title",v?.hint||"Нет свежих данных");liveSet(n,"className","carrier-signal "+(v?.tone==="good"?"good session-on":"muted"))});if(!d.available){document.querySelectorAll("[data-live=recent_count]").forEach(n=>liveText(n,"—"))}liveText(status,d.available||d.ktalk_available?"":"Статистика временно недоступна");}function renderLiveError(){const status=document.getElementById("live-status");liveText(status,"Нет связи · предыдущие данные");document.querySelectorAll("[data-transport],[data-live=state],[data-live=ktalk_state],[data-live=ktalk_sync],[data-live=ktalk_sync_short]").forEach(n=>{liveText(n,"Нет свежих данных");liveSet(n,"className","muted")});document.querySelectorAll("[data-carrier-state]").forEach(n=>{liveText(n,"Нет свежих данных");liveSet(n,"title","Нет свежих данных");liveSet(n,"className","carrier-signal muted")});document.querySelectorAll("[data-live=recent_count]").forEach(n=>liveText(n,"—"));document.querySelectorAll("[data-live=state]").forEach(n=>{liveText(n,"Нет свежих данных");liveSet(n,"className","warn")})}function flushDeferredLive(){if(document.hidden||!pendingLivePayload||typeof contentGesture!=="undefined"&&(contentGesture?.axis==="horizontal"||swipeMotion))return;const payload=pendingLivePayload;pendingLivePayload=null;try{renderLivePayload(payload)}catch(e){renderLiveError()}}async function refreshLive(){if(document.hidden||liveBusy)return;if(["access","awg"].includes(document.documentElement.dataset.activeScreen))return;clearTimeout(liveTimer);liveTimer=null;liveBusy=true;lastAttempt=Date.now();const ac=new AbortController();liveAbort=ac;liveCancelHidden=false;const timeout=setTimeout(()=>ac.abort(),5000);try{const r=await fetch("/?view=snapshot",{cache:"no-store",credentials:"same-origin",signal:ac.signal});if(!r.ok)throw Error("HTTP");const payload=await r.json();if(document.hidden||liveCancelHidden)return;if(typeof contentGesture!=="undefined"&&(contentGesture?.axis==="horizontal"||swipeMotion)){pendingLivePayload=payload;return}renderLivePayload(payload)}catch(e){if(document.hidden||liveCancelHidden)return;pendingLivePayload=null;renderLiveError()}finally{clearTimeout(timeout);liveAbort=null;liveBusy=false;if(!document.hidden){clearTimeout(liveTimer);liveTimer=null;if(liveCancelHidden){liveCancelHidden=false;requestFresh(REFRESH_MS)}else liveTimer=setTimeout(()=>{liveTimer=null;refreshLive()},REFRESH_MS)}}}function requestFresh(minAge){if(document.hidden||liveBusy)return;if(["access","awg"].includes(document.documentElement.dataset.activeScreen)){clearTimeout(liveTimer);liveTimer=null;return}const age=lastAttempt===null?Infinity:Math.max(0,Date.now()-lastAttempt);if(age>=minAge){refreshLive();return}if(liveTimer===null)liveTimer=setTimeout(()=>{liveTimer=null;refreshLive()},Math.max(0,REFRESH_MS-age))}function visibility(){clearTimeout(liveTimer);liveTimer=null;if(document.hidden){if(pendingLivePayload){pendingLivePayload=null;lastAttempt=null}if(liveAbort){liveCancelHidden=true;lastAttempt=null;liveAbort.abort()}}else requestFresh(REFRESH_MS)}document.addEventListener("visibilitychange",visibility);window.addEventListener("beforeinstallprompt",e=>e.preventDefault());const screenNames=["home","access","traffic","system","awg"];let currentScreen=null;function navState(){if(typeof abortSwipe==="function")abortSwipe();const name=screenNames.includes(location.hash.slice(1))?location.hash.slice(1):"access";document.querySelectorAll("main > div[data-screen]").forEach(n=>liveSet(n,"hidden",n.dataset.screen!==name));document.querySelectorAll("nav a").forEach(a=>{if(a.hash==="#"+name)a.setAttribute("aria-current","location");else a.removeAttribute("aria-current")});document.documentElement.dataset.activeScreen=name;if(currentScreen!==name){currentScreen=name;window.scrollTo({top:0,left:0,behavior:"instant"})}if(typeof scheduleHomeFit==="function")scheduleHomeFit();requestFresh(REFRESH_MS)}function activateScreen(name){if(!screenNames.includes(name))return;const hash="#"+name;if(location.hash!==hash){try{history.pushState(null,"",hash)}catch(err){location.hash=hash}}navState()}document.querySelectorAll("nav a").forEach(a=>a.addEventListener("click",e=>{if(e.defaultPrevented||e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();activateScreen(a.hash.slice(1))}));window.addEventListener("hashchange",navState);window.addEventListener("popstate",navState);window.addEventListener("pageshow",e=>{if(e.persisted)navState()});navState();/* NAV_REFRESH_END *//* THEME_CONTROLLER_START */document.documentElement.dataset.theme="light";document.querySelector("meta[name=theme-color]").content="#f6f6f6";/* THEME_CONTROLLER_END *//* FLOW_CORE_READONLY_START */const flowButton=document.getElementById("flow-core-check"),flowBadge=document.getElementById("flow-core-dns"),flowIP=document.getElementById("flow-core-ip"),flowDetail=document.getElementById("flow-core-detail");let flowRequested=false;async function checkFlowCore(){if(!flowButton||flowButton.disabled)return;flowRequested=true;flowButton.disabled=true;flowBadge.textContent="Проверка…";delete flowBadge.dataset.state;flowDetail.hidden=true;const ac=new AbortController(),timeout=setTimeout(()=>ac.abort(),18000);try{const r=await fetch("/?view=flow-core",{credentials:"same-origin",cache:"no-store",signal:ac.signal});if(!r.ok)throw Error("HTTP");const v=await r.json();flowIP.textContent=v.ip;flowBadge.textContent=v.dns==="Совпадает"?"DNS совпадает":v.dns;flowBadge.dataset.state=v.dns==="Совпадает"&&v.sync==="Активна"?"good":"warn";flowDetail.textContent="Автосмена IP: "+v.sync.toLowerCase()+" · "+v.vpn;flowDetail.title="Проверено "+new Date().toLocaleTimeString("ru-RU");flowDetail.hidden=false}catch(e){flowBadge.textContent="Не проверено";flowBadge.dataset.state="warn";flowIP.textContent="—";flowDetail.textContent="Не удалось проверить. Повтори позже.";flowDetail.hidden=false}finally{clearTimeout(timeout);flowButton.disabled=false;scheduleHomeFit()}}if(flowButton){flowButton.addEventListener("click",checkFlowCore);const checkVisible=()=>{if(!flowRequested&&document.documentElement.dataset.activeScreen==="home"&&!document.hidden)checkFlowCore()};new MutationObserver(checkVisible).observe(document.documentElement,{attributes:true,attributeFilter:["data-active-screen"]});document.addEventListener("visibilitychange",checkVisible);checkVisible()}/* FLOW_CORE_READONLY_END */'+awg_panel.JS+paired_panel.JS+'</script></html>'
class PairedLTE:
    def preflight(self):
        with LOCK:
            if not ready() or not confirmed(): raise paired_access.PairError('Сначала подтвердите синхронизацию LTE.')
            doc=load()
            if bundle_rooms(doc,read_reserve_room()) is None: raise paired_access.PairError('Сначала настройте обе комнаты LTE.')
            if len(doc['users'])>=100:raise paired_access.PairError('Достигнут лимит LTE пользователей.')
    def has(self,uid):
        with LOCK:return any(u['id']==uid for u in load()['users'])
    def issue(self,uid,name):return create_for_carrier('bundle',uid,name)
    def export(self,uid):return copy_bundle(uid)
    def legacy_name(self,uid):
        with LOCK:
            row=next((x for x in load()['users'] if x['id']==uid and not x['owner']),None)
            if not row:raise paired_access.PairError('Исходный LTE-ключ защищён или отсутствует.')
            return row['name']
    def retirement_guard(self,uid):
        with LOCK:
            row=next((x for x in load()['users'] if x['id']==uid),None)
            if row and row['owner']:raise paired_access.PairError('Исходный LTE-ключ защищён от удаления.')
            return {'lte':paired_access.digest(row['key'])} if row else {}
    def retire(self,uid,check_only=False,retry=False):
        with LOCK:
            if not ready():raise paired_access.PairError('МТС Линк недоступен.')
            row=next((x for x in load()['users'] if x['id']==uid),None)
            if row and row['owner']:raise paired_access.PairError('Исходный LTE-ключ защищён.')
            binding=paired_access.receipts(STATE).get(uid,{}).get('lte')
            if binding:
                if row and paired_access.digest(row['key'])!=binding:raise paired_access.PairError('Ключ LTE изменился.')
                if any(x['id']!=uid and paired_access.digest(x['key'])==binding for x in load()['users']):
                    raise paired_access.PairError('Ключ LTE теперь принадлежит другому профилю.')
            if check_only and row:raise paired_access.PairError('Управляемая запись LTE ещё существует.')
            if not confirmed():
                pending=apply_record()
                if check_only or not retry or row or pending.get('status')!='pending' or pending.get('removing')!=uid or pending.get('digest')!=ring_digest():
                    raise paired_access.PairError('МТС Линк не подтвердил список ключей.')
                # Only this user's own unchanged pending ring is safe to retry.
                mutate('sync','','')
            if not confirmed():raise paired_access.PairError('МТС Линк не подтвердил список ключей.')
            if row:mutate('delete',uid,'')
            if any(x['id']==uid for x in load()['users']) or not confirmed():
                raise paired_access.PairError('Отзыв LTE не подтверждён МТС Линк.')
            digest=ring_digest()
        try:
            reserve=reserve_snapshot()
            # Allow the independent reader to see this exact ring revision.
            # Only retry a concrete mismatch, never wait on a missing service.
            if not check_only:
                for delay in (.25,.65,1.1):
                    if not reserve or reserve.get('sync') is not False:break
                    time.sleep(delay)
                    reserve=reserve_snapshot()
        except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):reserve=None
        with LOCK:
            if ring_digest()!=digest or not confirmed() or any(x['id']==uid for x in load()['users']):
                raise paired_access.PairError('Список LTE изменился во время проверки.')
        return 'confirmed' if reserve and reserve.get('sync') is True else 'mismatch' if reserve and reserve.get('sync') is False else 'unverified'
    def _mts_export(self,uid):
        try:
            with LOCK:
                link=copy_bundle(uid)
                if not active(SERVICE) or not confirmed(): raise ValueError()
                return link
        except (ValueError,OSError,TypeError,KeyError,subprocess.SubprocessError):
            raise paired_access.PairError('МТС Линк не подтвердил LTE. Нажмите «Синхронизировать LTE».') from None
    def authoritative_export(self,uid):
        # The carrier links share a key. Confirmed MTS remains usable even
        # while the reserve is stale. No reserve proof is inferred from this.
        return self._mts_export(uid)
    def validate_export(self,uid):
        with LOCK:
            if not confirmed() or not active(SERVICE) or core_trial_pending():raise ValueError()
            doc=load()
            user=next((x for x in doc['users'] if x['id']==uid),None)
            return bundle_link(doc,user,read_reserve_room()) if user else None
    def live_export(self,uid):
        # Destructive retirement and owner attestation require both carrier proofs.
        link=self._mts_export(uid);code=reserve_proof_code(reserve_snapshot())
        if code!='CONFIRMED':raise paired_access.PairError(reserve_proof_message(code))
        if self._mts_export(uid)!=link:raise paired_access.PairError('LTE-ключ изменился во время проверки. Повторите.')
        return link

def paired_registry(): return paired_access.Registry(STATE,PairedLTE(),awg_manager.Manager(STATE))
@contextlib.contextmanager
def paired_side_guard(uid,side='lte'):
    # Take the fence before resolving membership. Old URLs are never allowed
    # to recreate, export or change an ID that is being deleted or retired.
    reg=paired_registry()
    with reg.lock():
        if paired_access.deleting(STATE,uid):raise paired_access.PairError('Пользователь удаляется или удалён.')
        row=paired_access.records(STATE).get(uid)
        if row:reg.verify_identity(uid,row,(side,))
        yield


def sync_paired_lte(uid,wait_seconds=12):
    # Existing access only. Reuse acknowledged MTS hot reload; never change key ring,
    # restart the RTC services, or generate/revoke credentials. The reserve supervisor
    # already watches ring content and the independent inventory is required.
    reg=paired_registry()
    with reg.lock():
        row=reg._checked_id(paired_access.records(STATE),uid)
        reg.verify_identity(uid,row,('lte',))
        if row['lte']=='not_requested':raise paired_access.PairError('У пользователя нет LTE-доступа.')
        with LOCK, core_operation_lock():
            if not ready():raise paired_access.PairError('МТС Линк недоступен или интеграция не подтверждена.')
            doc=load()
            if not any(u['id']==uid and u['active'] for u in doc['users']):
                raise paired_access.PairError('LTE-ключ отсутствует или заблокирован. Сначала проверьте карточку.')
            if bundle_rooms(doc,read_reserve_room()) is None:
                raise paired_access.PairError('Не настроены обе комнаты LTE.')
            digest=ring_digest()
            if not confirmed():
                try:resync()
                except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
                    raise paired_access.PairError('МТС Линк не подтвердил применение ключей. Повторите синхронизацию позже.') from None
            if not confirmed() or ring_digest()!=digest:
                raise paired_access.PairError('Состояние LTE изменилось. Повторите проверку.')
        deadline=time.monotonic()+wait_seconds
        while True:
            reserve=reserve_snapshot();code=reserve_proof_code(reserve)
            with LOCK:
                if ring_digest()!=digest or not confirmed():
                    raise paired_access.PairError('Состояние LTE изменилось. Повторите проверку.')
            if code=='CONFIRMED':return {'ok':True,'message':'LTE подтверждён в МТС Линк и Контур.Толк. '+('Повторите незавершённый выпуск в карточке.' if row['lte']=='pending' else 'Ключ можно копировать.')}
            if code in ('ROOM_NOT_CONFIGURED','SERVICE_STOPPED','RING_INVENTORY_UNAVAILABLE') or time.monotonic()>=deadline:
                raise paired_access.PairError('МТС Линк подтверждён. '+reserve_proof_message(code))
            time.sleep(min(1,max(0,deadline-time.monotonic())))

def legacy_lte_bulk(token=None):
    reg=paired_registry()
    with reg.lock(), LOCK, core_operation_lock():
        if not ready() or not confirmed():
            raise paired_access.PairError('Сначала подтвердите синхронизацию LTE.')
        rows=paired_access.records(STATE)
        doc=load()
        owner_links=[uid for uid,row in rows.items() if row['owner'] and row['tested'] and row['mode']=='both']
        if not owner_links:
            raise paired_access.PairError('Сначала выпустите новый доступ владельца и подтвердите LTE и Wi-Fi на телефоне.')
        try:
            # Both credentials must still be live; do not retire old keys after stale attestation.
            reg.lte.live_export(owner_links[0])
            reg.wifi.export(owner_links[0])
        except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
            raise paired_access.PairError('Новый доступ владельца не подтверждён. Старые ключи не изменены.') from None
        retired=paired_access.deletions(STATE)
        candidates=[u for u in doc['users'] if not u['owner'] and u['id'] not in rows and u['id'] not in retired]
        proof=hmac.new(owner_links[0].encode(),(ring_digest()+':' + ':'.join(sorted(u['id'] for u in candidates))).encode(),hashlib.sha256).hexdigest()[:32]
        if token is None:
            return {'count':len(candidates),'token':proof}
        if not isinstance(token,str) or not hmac.compare_digest(token,proof):
            raise paired_access.PairError('Список ключей изменился. Откройте подтверждение заново.')
        if not candidates:return {'count':0,'message':'Старых LTE-ключей нет.'}
        old=RING.read_text();before={u['key'] for u in doc['users'] if u['active']}
        ids={u['id'] for u in candidates}
        doc['users']=[u for u in doc['users'] if u['id'] not in ids];validate(doc)
        after={u['key'] for u in doc['users'] if u['active']}
        check=checkpoint() if before!=after else None
        atomic(STATE/'keys.backup',old)
        if check: record_pending()
        save(doc)
        if check:
            try: reload_confirm(check,len(after),(0,len(before-after)))
            except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
                return {'count':len(ids),'message':'Старые ключи удалены из списка, но применение ядром не подтверждено. Проверьте синхронизацию; автоматически они не восстановлены.'}
        else:
            rec=apply_record();rec['digest']=ring_digest();atomic(STATE/'apply.json',json.dumps(rec))
        return {'count':len(ids),'message':'Старые LTE-ключи отозваны: '+str(len(ids))+'. Проверьте синхронизацию Толка.'}

def paired_status():
    # Pair records and protocol stores are read separately. On explicit Users refresh, sample the fixed local reserve endpoint once; historical counters remain cached.
    reg=paired_registry()
    def versions():
        out=[]
        for path in (STATE/'paired-users.json',STATE/'paired-deletions.json',STATE/'paired-receipts.json',RING,STATE/'apply.json',STATE/'awg-manager'/'clients.json'):
            try:
                st=path.stat();out.append((st.st_ino,st.st_mtime_ns))
            except FileNotFoundError:out.append(None)
        return out
    before=versions()
    ledger=paired_access.receipts(STATE)
    history=paired_access.deletions(STATE)
    links=reg.status();archived=reg.archived();ids={r['id'] for r in links};lte={};lte_ok=False;bundle_ok=False
    lte_read=False;conflicts=set()
    try:
        with LOCK:
            doc=load();lte_read=True;lte_ok=ready() and confirmed();bundle_ok=bundle_rooms(doc,read_reserve_room()) is not None
            for u in doc['users']:
                if u['id'] in history and history[u['id']]['phase']=='archived':
                    conflicts.add(u['id'])
                if u['id'] in ids:
                    binding=ledger.get(u['id'],{}).get('lte')
                    conflict=u['owner'] or bool(binding and binding!=paired_access.digest(u['key']))
                    if conflict:conflicts.add(u['id'])
                    lte[u['id']]={'active':u['active'],'confirmed':lte_ok and bundle_ok and not conflict,'kid':key_id(u['key']),'conflict':conflict}
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):pass
    with SNAPSHOT_LOCK: snap=SNAPSHOT
    reserve=snap[3] if snap and time.monotonic()-snap[0]<=SNAPSHOT_MAX_AGE else None
    if snap and time.monotonic()-snap[0]<=SNAPSHOT_MAX_AGE:
        for row in lte.values():
            row['mts_traffic']=key_traffic(snap[1],row['kid']);row['ktalk_traffic']=key_traffic((reserve or {}).get('stats'),row['kid'])
    try:wifi=awg_manager.Manager(STATE).probe(bindings=ledger)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):wifi={'ready':False,'rows':[],'prior':[]}
    try:live_reserve=reserve_snapshot() if lte and bundle_ok else reserve
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):live_reserve=None
    for w in wifi.get('rows',[]):
        if w.get('status')=='conflict' or history.get(w['id'],{}).get('phase')=='archived':
            conflicts.add(w['id'])
    if before!=versions():raise paired_access.PairError('Список изменился. Обновите его.')
    return {'lte_read':lte_read,'conflicts':sorted(conflicts),'users':links,'archived':archived,'lte':lte,'lte_ready':lte_ok and bundle_ok,'ktalk_sync':(live_reserve or {}).get('sync'),'ktalk_proof':reserve_proof_code(live_reserve),'wifi':wifi,'migration_ready':paired_access.migration_gate(STATE) and (not any(r['owner'] for r in links) or any(r['owner'] and r['tested'] and lte.get(r['id'],{}).get('active') and lte.get(r['id'],{}).get('confirmed') and (live_reserve or {}).get('sync') is True and any(w['id']==r['id'] and w['active'] for w in wifi.get('rows',[])) for r in links))}

class Handler(BaseHTTPRequestHandler):
    timeout=20
    def log_message(self,*a): pass
    def send(self,status,body='',headers=(),nonce='',content_type='text/html; charset=utf-8'):
        raw=body if isinstance(body,bytes) else body.encode(); self.send_response(status)
        for k,v in [('Content-Type',content_type),('Cache-Control','no-store'),('Referrer-Policy','no-referrer'),('X-Content-Type-Options','nosniff'),('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' blob:; manifest-src 'self'; script-src 'nonce-"+nonce+"'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"),('Content-Length',str(len(raw))),*headers]: self.send_header(k,v)
        self.end_headers(); self.wfile.write(raw)
    def auth(self):
        if len(self.headers.get_all('Host',[]))!=1 or self.headers.get('Host') not in ('127.0.0.1:8790','localhost:8790'): self.send(403,'Forbidden');return False
        if len(self.headers.get_all('Authorization',[]))!=1 or not hmac.compare_digest(self.headers.get('Authorization','').encode(),b'Basic '+base64.b64encode(('admin:'+self.server.password).encode())):
            self.send(401,'Login required',[('WWW-Authenticate','Basic realm="Obhodus Manager"')]);return False
        if self.path.split('?',1)[0]!='/': self.send(404,'Not found');return False
        return True
    def render(self,status,message=''):
        nonce=secrets.token_urlsafe(24)
        try:
            body=page(self.server.csrf,message,nonce)
        except (OSError,ValueError,TypeError,KeyError,IndexError,sqlite3.Error,subprocess.SubprocessError):
            self.send(503,'Не удалось прочитать состояние панели. Повторите проверку.',content_type='text/plain; charset=utf-8')
            return
        self.send(status,body,nonce=nonce)
    def do_GET(self):
        if not self.auth(): return
        if self.path=='/?view=manifest':
            self.send(200,json.dumps(app_manifest(),ensure_ascii=False),content_type='application/manifest+json')
        elif self.path in ('/?view=icon192','/?view=icon512'):
            self.send(200,app_icon(int(self.path[-3:])),content_type='image/png')
        elif self.path=='/?view=paired-status':
            try: self.send(200,json.dumps(paired_status(),ensure_ascii=False),content_type='application/json; charset=utf-8')
            except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError): self.send(503,json.dumps({'error':'Проверка пользователей не завершена.'},ensure_ascii=False),content_type='application/json; charset=utf-8')
        elif self.path.startswith('/?view=awg-template-receipt&id='):
            request_id=self.path.removeprefix('/?view=awg-template-receipt&id=')
            try:self.send(200,json.dumps(awg_manager.Manager(STATE).template_receipt(request_id)),content_type='application/json; charset=utf-8')
            except (OSError,ValueError,TypeError,KeyError):self.send(400,json.dumps({'error':'Результат сохранения не подтверждён.'},ensure_ascii=False),content_type='application/json; charset=utf-8')
        elif self.path=='/?view=awg-status':
            try: self.send(200,json.dumps(awg_manager.Manager(STATE).probe(bindings=paired_access.receipts(STATE)),ensure_ascii=False),content_type='application/json; charset=utf-8')
            except awg_manager.AwgError as e: self.send(503,json.dumps({'ready':False,'error':str(e)},ensure_ascii=False),content_type='application/json; charset=utf-8')
            except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError): self.send(503,json.dumps({'ready':False,'error':'Проверка AmneziaWG не завершена.'},ensure_ascii=False),content_type='application/json; charset=utf-8')
        elif self.path=='/?view=flow-core':
            self.send(200,json.dumps(flow_core_health(),ensure_ascii=False),content_type='application/json; charset=utf-8')
        elif self.path=='/?view=snapshot':
            try: self.send(200,json.dumps(combined_telemetry(),ensure_ascii=False),content_type='application/json; charset=utf-8')
            except (OSError,ValueError,TypeError,subprocess.SubprocessError): self.send(503,'{}',content_type='application/json; charset=utf-8')
        elif self.path=='/?view=history':
            self.send(200,json.dumps(history_telemetry(),ensure_ascii=False),content_type='application/json; charset=utf-8')
        elif self.path=='/?view=telemetry':
            try: self.send(200,json.dumps(telemetry(),ensure_ascii=False),content_type='application/json; charset=utf-8')
            except (OSError,ValueError,TypeError,subprocess.SubprocessError): self.send(503,'{}',content_type='application/json; charset=utf-8')
        else: self.render(200)
    def do_POST(self):
        if not self.auth():return
        if self.path!='/': self.send(404,'Not found');return
        try:
            if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))!=1:
                self.send(400,'Invalid request');return
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=65536 or self.headers.get_content_type()!='application/x-www-form-urlencoded': raise ValueError('Invalid request')
            payload=self.rfile.read(n)
            if len(payload)!=n:self.send(400,'Invalid request');return
            raw_body=payload.decode()
            fields=parse_qs(raw_body,strict_parsing=True,max_num_fields=6,keep_blank_values=True)
            if any(len(v)!=1 for v in fields.values()) or not hmac.compare_digest(fields.get('csrf',[''])[0].encode(),self.server.csrf.encode()):
                self.send(403,'Forbidden');return
            if fields.get('action',[''])[0] not in ('awg_template','pair_issue','pair_retry','pair_attest','pair_export','pair_qr','pair_lte_qr','pair_export_wifi','pair_qr_wifi','pair_sync_lte','pair_delete','pair_delete_verify','pair_legacy_preview','pair_legacy_revoke'):
                fields=parse_qs(raw_body,strict_parsing=True,max_num_fields=6)
            action=fields.get('action',[''])[0]
            if action.startswith('pair_'):
                allowed={'pair_export_lte':{'csrf','action','id'},'pair_qr_lte':{'csrf','action','id'},'pair_delete':{'csrf','action','id','proof'},'pair_delete_verify':{'csrf','action','id'},'pair_sync_lte':{'csrf','action','id'},'pair_export_wifi':{'csrf','action','id'},'pair_qr_wifi':{'csrf','action','id'},'pair_legacy_preview':{'csrf','action'},'pair_legacy_revoke':{'csrf','action','id'},'pair_export':{'csrf','action','id'},'pair_qr':{'csrf','action','id'},'pair_lte_qr':{'csrf','action','id'},'pair_issue':{'csrf','action','id','name','mode','owner'},'pair_retry':{'csrf','action','id'},'pair_attest':{'csrf','action','id','proof'}}
                if action not in allowed or set(fields)!=allowed[action] or self.headers.get('Accept')!=('image/png' if action in ('pair_qr','pair_lte_qr','pair_qr_wifi','pair_qr_lte') else 'application/json') or n>4096:raise ValueError('Invalid request')
                try:
                    reg=paired_registry();uid=fields.get('id',[''])[0]
                    if action=='pair_delete':
                        if fields['proof'][0]!='delete_user':raise paired_access.PairError('Подтвердите удаление пользователя.')
                        result=reg.delete(uid)
                    elif action=='pair_delete_verify':result=reg.verify_deletion(uid)
                    elif action=='pair_sync_lte':result=sync_paired_lte(uid)
                    elif action=='pair_export_lte':result={'uri':reg.unified(uid,'lte')}
                    elif action=='pair_export_wifi':result={'uri':reg.unified(uid,'wifi')}
                    elif action=='pair_legacy_preview':result=legacy_lte_bulk()
                    elif action=='pair_legacy_revoke':result=legacy_lte_bulk(uid)
                    elif action=='pair_issue':
                        own=fields['owner'][0]
                        if own not in ('yes','no'):raise ValueError('Invalid owner')
                        result=reg.issue(uid,fields['name'][0],fields['mode'][0],own=='yes')
                    elif action=='pair_retry':result=reg.retry(uid)
                    elif action=='pair_export':result={'uri':reg.unified(uid)}
                    elif action in ('pair_qr','pair_lte_qr','pair_qr_wifi','pair_qr_lte'):
                        value=reg.lte_export(uid) if action=='pair_lte_qr' else reg.unified(uid,{'pair_qr_wifi':'wifi','pair_qr_lte':'lte'}.get(action))
                        self.send(200,awg_manager.qr_payload(value),content_type='image/png')
                        return
                    else:
                        if fields['proof'][0]!='tested_both':raise ValueError('Необходимо проверить оба профиля.')
                        reg.attest(uid);result={'ok':True}
                    self.send(202 if result.get('archived') is False else 200,json.dumps(result,ensure_ascii=False),content_type='application/json; charset=utf-8')
                except (paired_access.PairError,awg_manager.AwgError) as e:self.send(400,json.dumps({'error':str(e)},ensure_ascii=False),content_type='application/json; charset=utf-8')
                except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):self.send(400,json.dumps({'error':'Действие не завершено. Проверьте карточку и повторите.'},ensure_ascii=False),content_type='application/json; charset=utf-8')
                return
            if action.startswith('awg_'):
                expected={'awg_template':{'csrf','action','config'},'awg_create':{'csrf','action','id','name'},'awg_export':{'csrf','action','id'},'awg_qr':{'csrf','action','id'},'awg_revoke':{'csrf','action','id'},'awg_block':{'csrf','action','id'},'awg_unblock':{'csrf','action','id'},'awg_delete':{'csrf','action','id'},'awg_revoke_existing':{'csrf','action','id'},'awg_updates':{'csrf','action'}}
                template_fields=action=='awg_template' and set(fields) in ({'csrf','action','config'},{'csrf','action','config','id'})
                if action=='awg_template' and not template_fields:
                    self.send(400,json.dumps({'error':'Выберите файл .conf или вставьте его текст.'},ensure_ascii=False),content_type='application/json; charset=utf-8');return
                if action not in expected or (set(fields)!=expected[action] and not template_fields) or (n>4096 and action!='awg_template'): raise ValueError('Invalid request')
                if self.headers.get('Accept')!=('image/png' if action=='awg_qr' else 'application/json'): raise ValueError('Invalid request')
                try:
                    uid=fields.get('id',[''])[0]
                    if action in ('awg_revoke','awg_delete'):
                        result=paired_registry().delete(uid,legacy_side='wifi')
                        self.send(200 if result['ok'] else 202,json.dumps(result,ensure_ascii=False),content_type='application/json; charset=utf-8')
                        return
                    with paired_side_guard(uid,'wifi'):
                        if action=='awg_revoke_existing' and any(v.get('wifi')==uid for v in paired_access.receipts(STATE).values()):
                            raise paired_access.PairError('Профиль принадлежит пользователю. Проверьте его карточку.')
                        if action in ('awg_block','awg_unblock') and (paired_access.protected(STATE,fields['id'][0]) or paired_access.pending(STATE,fields['id'][0],'wifi')):raise awg_manager.AwgError('Доступ владельца защищён или выпуск ещё не завершён.')
                        if action=='awg_revoke_existing' and fields['id'][0] not in paired_access.records(STATE) and not paired_registry().migration_allowed():raise awg_manager.AwgError('Сначала подтвердите проверку обоих новых профилей владельца.')
                        if action=='awg_create' and fields['id'][0] in paired_access.records(STATE):raise awg_manager.AwgError('Продолжите выпуск в карточке пользователя.')
                        awg=awg_manager.Manager(STATE)
                        if action=='awg_template': awg.template(fields['config'][0],fields.get('id',[None])[0]); result={'ok':True}
                        elif action=='awg_create': result={'config':awg.create(fields['name'][0],fields['id'][0])}
                        elif action=='awg_export': result={'config':awg.export(fields['id'][0])}
                        elif action=='awg_updates': result=awg.updates()
                        elif action=='awg_qr': self.send(200,awg.qr(fields['id'][0]),content_type='image/png'); return
                        elif action=='awg_revoke_existing': awg.revoke_existing(fields['id'][0]); result={'ok':True}
                        elif action in ('awg_block','awg_unblock'): awg.set_access(fields['id'][0],action=='awg_unblock'); result={'ok':True}
                        else: raise ValueError('Invalid request')
                    self.send(200,json.dumps(result,ensure_ascii=False),content_type='application/json; charset=utf-8')
                except (awg_manager.AwgError,paired_access.PairError) as e: self.send(400,json.dumps({'error':str(e)},ensure_ascii=False),content_type='application/json; charset=utf-8')
                except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError): self.send(400,json.dumps({'error':'Не удалось проверить конфигурацию AmneziaWG. Ключи пользователей не изменялись.' if action=='awg_template' else 'Операция AmneziaWG не завершена.'},ensure_ascii=False),content_type='application/json; charset=utf-8')
                return
            if n>4096: raise ValueError('Invalid request')
            if action=='copy_bundle':
                if self.headers.get('Accept')!='application/json': raise ValueError('Invalid request')
                uid=fields.get('id',[''])[0]
                if uid in paired_access.records(STATE):uri=paired_registry().lte_export(uid)
                else:
                    with paired_side_guard(uid):
                        if uid in paired_access.records(STATE):raise ValueError()
                        uri=copy_bundle(uid)
                self.send(200,json.dumps({'uri':uri},ensure_ascii=False),content_type='application/json; charset=utf-8'); return
            if action in ('create_mts','create_ktalk','create_bundle'):
                uid=fields.get('id',[''])[0]
                with paired_side_guard(uid):
                    if uid in paired_access.records(STATE):raise ValueError('Продолжите выпуск в карточке пользователя.')
                    uri=create_for_carrier({'create_mts':'mtslink','create_ktalk':'ktalk','create_bundle':'bundle'}[action],uid,fields.get('name',[''])[0])
                if self.headers.get('Accept')=='application/json':
                    self.send(200,json.dumps({'uri':uri},ensure_ascii=False),content_type='application/json; charset=utf-8'); return
            elif action=='check_updates':
                with LOCK: check_updates()
            elif action=='set_budget':
                with LOCK: set_budget(fields.get('name',[''])[0])
            elif action=='renew_billing':
                renew_billing(fields.get('id',[''])[0])
            else:
                if action not in ('block','enable','rotate','delete','sync'):raise ValueError('Invalid action')
                uid=fields.get('id',[''])[0]
                if action=='delete':
                    result=paired_registry().delete(uid,legacy_side='lte')
                    if self.headers.get('Accept')=='application/json':
                        self.send(200 if result['ok'] else 202,json.dumps(result,ensure_ascii=False),content_type='application/json; charset=utf-8')
                    else:self.send(303,headers=[('Location','/#access')])
                    return
                with paired_side_guard(uid):
                    if action=='rotate' and uid in paired_access.records(STATE):
                        raise paired_access.PairError('Для парного доступа используйте «Удалить пользователя».')
                    if action in ('block','enable','rotate') and (paired_access.protected(STATE,uid) or paired_access.pending(STATE,uid,'lte')):raise ValueError('Доступ владельца защищён или выпуск ещё не завершён.')
                    mutate(action,uid,fields.get('name',[''])[0])
                if self.headers.get('Accept')=='application/json':
                    self.send(200,json.dumps({'ok':True}),content_type='application/json; charset=utf-8');return
            self.send(303,headers=[('Location','/#traffic' if action=='set_budget' else '/#system' if action in ('check_updates','renew_billing') else '/#access')])
        except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
            if self.headers.get('Accept')=='application/json':
                known=locals().get('action')
                message='Не удалось проверить конфигурацию AmneziaWG. Выберите файл заново.' if known=='awg_template' else ('Создание не подтверждено. Проверьте синхронизацию и список пользователей.' if known in ('create_mts','create_ktalk','create_bundle','pair_issue') else 'Запрос не подтверждён. Повторите проверку.')
                self.send(400,json.dumps({'error':message},ensure_ascii=False),content_type='application/json; charset=utf-8'); return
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
def alert_worker(stop):
    import telegram_alerts as alerts
    # Separate worker: Telegram latency cannot delay collection or VPN access.
    while not stop.wait(HISTORY_INTERVAL):
        try:
            if not (STATE/'telegram-alerts.json').is_file(): continue
            with SNAPSHOT_LOCK: snap=SNAPSHOT
            fresh=snap is not None and 0<=time.monotonic()-snap[0]<=SNAPSHOT_MAX_AGE
            healthy=bool(fresh and snap[1] and snap[1].get('link')=='up')
            res=snap[2] if fresh else {}
            disk=100*res['disk_used']/res['disk_total'] if res.get('disk_total') and 'disk_used' in res else None
            alerts.tick(STATE,healthy=healthy,disk=disk,billing=billing_settings())
        except (OSError,ValueError,TypeError,KeyError,RuntimeError,AttributeError): continue
def serve():
    s=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    s.password=(STATE/'password').read_text().strip();s.csrf=secrets.token_urlsafe(32)
    stop=threading.Event()
    worker=threading.Thread(target=history_worker,args=(stop,),daemon=True,name='traffic-history')
    worker.start()
    threading.Thread(target=alert_worker,args=(stop,),daemon=True,name='telegram-alerts').start()
    try: s.serve_forever()
    finally: stop.set(); s.server_close()
if __name__=='__main__':
    modes={'install':install,'serve':serve,'diagnose':lambda:print(json.dumps(diagnostic(),indent=2)),'diagnose-lte':lambda:print(json.dumps(lte_diagnostics(),ensure_ascii=False)),'attach':attach,'check-updates':lambda: print(json.dumps(check_updates()))}
    if len(sys.argv)!=2 or sys.argv[1] not in modes: raise SystemExit('Usage: manager.py install|serve|diagnose|diagnose-lte|attach|check-updates')
    modes[sys.argv[1]]()
