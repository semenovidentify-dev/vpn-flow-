#!/usr/bin/env python3
"""Obhodus Manager 1.3.5: compact access controls and separate carrier history."""
from functools import lru_cache
from calendar import monthrange
import base64, contextlib, fcntl, getpass, hashlib, hmac, html, json, os, re, secrets, shutil, sqlite3, stat, subprocess, sys, tempfile, threading, time, uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote
from urllib.request import Request, urlopen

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
def core_trial_pending():
    return (STATE/'core-trial.json').exists()
@contextlib.contextmanager
def core_operation_lock():
    fd=os.open(STATE/'core-operation.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX)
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
        atomic(STATE/'keys.backup',old)
        if check: record_pending()
        save(doc)
        if check: reload_confirm(check,len(after),(len(after-before),len(before-after)))
        else:
            rec=apply_record()
            rec['digest']=ring_digest()
            atomic(STATE/'apply.json',json.dumps(rec))
        return created
def create_for_carrier(provider,request_id,name):
    if provider not in ('mtslink','ktalk','bundle') or not re.fullmatch('[a-f0-9]{32}',request_id): raise ValueError('Некорректный запрос создания')
    room=read_reserve_room() if provider in ('ktalk','bundle') else None
    if provider in ('ktalk','bundle') and not room: raise ValueError('Нет проверенной комнаты Контур.Толк')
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
def read_stats_at(url):
    # Only the two fixed local endpoints are used by callers. Never forward a browser-supplied URL.
    from urllib.request import build_opener, ProxyHandler
    try:
        with build_opener(ProxyHandler({})).open(url,timeout=1) as response:
            raw=response.read(1024*1024+1)
        if len(raw)>1024*1024: return None
        return validate_stats(json.loads(raw))
    except (OSError,ValueError,TypeError): return None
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
    stats=read_stats_at(KTALK_STATS) if running else None
    sync=None
    # Only a core explicitly reporting its active ring IDs may prove synchronization.
    ids=stats.get('ring_key_ids') if stats and stats.get('link')=='up' else None
    if isinstance(ids,list) and 1<=len(ids)<=100 and all(isinstance(k,str) and re.fullmatch('[a-f0-9]{16}',k) for k in ids) and len(ids)==len(set(ids)):
        try: sync=set(ids)=={key_id(u['key']) for u in load()['users'] if u['active']}
        except (OSError,ValueError,KeyError,TypeError): pass
    return {'configured':True,'running':running,'stats':stats,'sync':sync}
def reserve_label(reserve):
    if reserve is None: return 'Нет свежих данных'
    if not reserve['configured']: return 'Не настроен'
    if reserve['running'] is False: return 'Остановлен'
    link=(reserve['stats'] or {}).get('link')
    return {'up':'Комната доступна','down':'Связь потеряна','connecting':'Подключение'}.get(link,'Статистика недоступна')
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
def primary_state(stats,running):
    link=stats.get('link') if stats else None
    return 'Остановлен' if not running else {'up':'Комната доступна','down':'Связь потеряна','connecting':'Подключение'}.get(link,'Статистика недоступна')
def primary_state_class(stats,running):
    return 'good' if running and stats and stats.get('link')=='up' else 'warn'
def reserve_state_class(reserve):
    return 'good' if reserve and reserve.get('running') and reserve['stats'] and reserve['stats'].get('link')=='up' else 'warn'
def transport_label(kid,mts,ktalk):
    online=[name for name,counts in (('МТС Линк',mts),('Контур.Толк',ktalk)) if counts is not None and counts.get(kid,0)>0]
    unknown=[name for name,counts in (('МТС Линк',mts),('Контур.Толк',ktalk)) if counts is None]
    if online:
        return 'Онлайн · '+' + '.join(online)+(' · '+', '.join(unknown)+': нет данных' if unknown else '')
    if unknown: return 'Нет данных · '+', '.join(unknown)
    return 'Офлайн'
def transport_values(stats,running,reserve):
    mts={} if running is False else online_counts(stats)
    ktalk=None
    if reserve is not None:
        if not reserve['configured'] or reserve['running'] is False: ktalk={}
        else: ktalk=online_counts(reserve['stats'])
    ids=set(mts or {})|set(ktalk or {})
    return {k:transport_label(k,mts,ktalk) for k in ids},transport_label('',mts,ktalk)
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
def live_values(stats,res,running,reserve=None):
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
    labels,default=transport_values(stats,running,reserve)
    ks=reserve['stats'] if reserve else None
    values['ktalk_traffic']=byte_label(traffic_total(ks['total']) if ks else None)
    return {'values':values,'healthy':running and link=='up','available':stats is not None,
            'transports':labels,'transport_default':default,'users':{k:byte_label(traffic_total(v)) for k,v in stats['keys'].items()} if stats else {},
            'ktalk_users':ktalk_user_values(ks),'ktalk_available':ks is not None,'ktalk_healthy':bool(ks and ks.get('link')=='up' and reserve.get('running')),'sessions':counts}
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
def publish_snapshot(stats,res,stamp=None,reserve=None):
    global SNAPSHOT
    stamp=time.monotonic() if stamp is None else stamp
    with SNAPSHOT_LOCK:
        SNAPSHOT=(stamp,stats,res,reserve)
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
    try:
        before=identity()
        candidate=read_stats()
        after=identity()
        if candidate is None or before!=after: return False
        stats=candidate
        return history_sample(stats,before['invocation'],int(time.time()))
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error,subprocess.SubprocessError): return False
    finally:
        if publish: publish_snapshot(stats,server_resources(),reserve=collect_reserve_history())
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
    s='<div class="stat-group"><h2>Трафик VPS <small>месяц · UTC</small></h2><div class="metrics triple">'
    for key,label in (('net_rx','Входящий'),('net_tx','Исходящий'),('net_total','Суммарно')):
        s+=metric(label,v[key],live=key)
    s+='</div><details class="screen-info"><summary>О трафике VPS</summary><p class="muted" data-live="net_stamp">'+html.escape(v['net_stamp'])+'</p><p class="muted" data-live="net_note">'+html.escape(v['net_note'])+'</p></details>'
    s+='<details class="budget"'+(' open' if budget else '')+'><summary>Месячный бюджет'+(' · не задан' if not budget else '')+'</summary><div class="metrics triple">'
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
def history_values(h,now,provider='mtslink'):
    prefix='ktalk_' if provider=='ktalk' else ''
    values={}
    for n in (1,7,30):
        p=h['periods'].get(n)
        values[prefix+'hist'+str(n)]=byte_label(p['up']+p['down']) if p and p['observed'] else '—'
    last=h.get('last')
    values[prefix+'hist_stamp']=('Замер: '+time.strftime('%d.%m %H:%M UTC',time.gmtime(last))+(' · данные устарели' if now-last>180 else '')) if last else 'Ожидание первого замера'
    days=h['days'] or [{'day':(utc_day(now)-timedelta(days=i)).isoformat(),'bytes':None} for i in range(6,-1,-1)]
    maximum=max((d['bytes'] or 0 for d in days),default=0)
    widths=[]
    for i,d in enumerate(days):
        values[prefix+'hist_day'+str(i)]=d['day'][5:]
        values[prefix+'hist_bytes'+str(i)]=byte_label(d['bytes'])
        widths.append(round(100*(d['bytes'] or 0)/maximum) if maximum else 0)
    return values,widths
def history_panel(pair=None,provider='mtslink'):
    v,widths=pair if pair is not None else history_values(history_summary(provider=provider),time.time(),provider)
    prefix='ktalk_' if provider=='ktalk' else ''
    bar='data-ktalk-history-bar' if provider=='ktalk' else 'data-history-bar'
    title='Контур.Толк' if provider=='ktalk' else 'МТС Линк'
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
def recent_activity(now=None):
    now=int(time.time()) if now is None else int(now)
    try:
        db=sqlite3.connect((STATE/'traffic.sqlite3').as_uri()+'?mode=ro',uri=True,timeout=1)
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
    v,widths=history_values(history_summary(),now)
    kv,kwidths=history_values(history_summary(provider='ktalk'),now,'ktalk')
    v.update(kv)
    v.update(network_values(network_month(),budget_gb(),now))
    try: doc=load()
    except (OSError,ValueError,KeyError,TypeError): doc=None
    v.update(personal_values(doc,now))
    v.update(personal_values(doc,now,'ktalk'))
    a=activity_values(doc,recent_activity(now))
    v['recent_count']=a['recent_count']
    return {'values':v,'widths':widths,'ktalk_widths':kwidths,'activity':a['activity']}
def telemetry():
    # The existing one-minute collector owns the read-only stats snapshot.
    # Browser refreshes never invoke systemctl or query olcRTC.
    with SNAPSHOT_LOCK: snap=SNAPSHOT
    age=time.monotonic()-snap[0] if snap else None
    if snap is None or not 0<=age<=SNAPSHOT_MAX_AGE:
        data=live_values(None,{},True)
    else:
        data=live_values(snap[1],snap[2],True,snap[3])
    data['sample_age']=int(age) if snap and 0<=age<=SNAPSHOT_MAX_AGE else None
    return data
def combined_telemetry():
    return {'live':telemetry(),'history':history_telemetry(),'billing':billing_notice()}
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
    return '<a id="home-payment" class="home-payment'+(' payment-soon' if n['visible'] else '')+'" href="'+html.escape(n['url'],quote=True)+'" target="_blank" rel="noopener noreferrer"><span class="payment-info"><small>Оплата VPS · Play2Go</small><strong id="home-payment-text">'+html.escape(n['text'].replace('Оплата VPS через ','Через ',1))+'</strong><small id="home-payment-caption">'+html.escape(n['caption'])+'</small></span><span class="home-payment-link">Оплатить</span></a>'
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
    title='Контур.Толк' if provider=='ktalk' else 'МТС Линк'
    return '<section class="today-card"><div class="today-primary"><small>'+title+' · сегодня, UTC</small><strong data-live="'+prefix+'hist1">'+html.escape(v[prefix+'hist1'])+'</strong></div><div class="today-secondary"><small>За 7 дней</small><strong data-live="'+prefix+'hist7">'+html.escape(v[prefix+'hist7'])+'</strong></div></section>'
def home_traffic_panel(stats,reserve,mts_history,ktalk_history):
    """Two carriers, three separately sourced periods; unknown is not zero."""
    ms=mts_history[0]; ks=ktalk_history[0]
    mt=stats['total'] if stats else None
    kt=reserve['stats']['total'] if reserve and reserve['stats'] else None
    rows=(('МТС Линк',('traffic',byte_label(traffic_total(mt))),('hist1',ms['hist1']),('hist7',ms['hist7'])),
          ('Контур.Толк',('ktalk_traffic',byte_label(traffic_total(kt))),('ktalk_hist1',ks['ktalk_hist1']),('ktalk_hist7',ks['ktalk_hist7'])))
    e=html.escape
    content='<section class="home-traffic"><h2>Трафик</h2><table aria-label="Трафик по подключениям"><thead><tr><th scope="col"><span class="sr-only">Подключение</span></th><th scope="col">Всего</th><th scope="col">Сегодня<small>UTC</small></th><th scope="col">7 дней</th></tr></thead><tbody>'
    for title,*cells in rows:
        content+='<tr><th scope="row">'+e(title)+'</th>'+''.join('<td><strong data-live="'+k+'">'+e(v)+'</strong></td>' for k,v in cells)+'</tr>'
    return content+'</tbody></table><small class="traffic-caption">Всего — с запуска ядра</small></section>'
def dashboard(doc,stats,d,recent=None,reserve=None):
    total=len(doc['users']) if doc else '—'
    state=primary_state(stats,d['vpn_active'])
    return '<div id="home" class="metrics">'+metric('Пользователи',total)+metric('С трафиком · 5 мин · МТС',activity_values(doc,recent() if recent is not None else recent_activity())['recent_count'],live='recent_count')+metric('МТС Линк',state,primary_state_class(stats,d['vpn_active']),live='state')+metric('Контур.Толк',reserve_label(reserve),reserve_state_class(reserve),live='ktalk_state')+'</div>'
def app_manifest():
    return {'id':'/','name':'Обходус Manager','short_name':'Обходус','lang':'ru',
            'start_url':'/','scope':'/','display':'standalone','background_color':'#1a1a1a',
            'theme_color':'#1a1a1a','icons':[{'src':'/?view=icon'+str(n),'sizes':str(n)+'x'+str(n),
            'type':'image/png','purpose':'any maskable'} for n in (192,512)]}
# Shared geometric cat mark, rendered without fonts or external assets.
# Coordinates stay inside the maskable icon's central safe circle.
# Quadratic curve segments are shared by the SVG and raster favicon.
CAT_START=(.27,.45)
CAT_CURVES=(((.26,.39),(.28,.29)),((.28,.235),(.325,.265)),((.36,.29),(.41,.34)),((.5,.315),(.59,.34)),((.64,.29),(.675,.265)),((.72,.235),(.72,.29)),((.74,.39),(.73,.45)),((.78,.53),(.71,.63)),((.64,.73),(.50,.73)),((.36,.73),(.29,.63)),((.22,.53),(.27,.45)))
def cat_outline():
    pts=[CAT_START]
    start=CAT_START
    for control,end in CAT_CURVES:
        for i in range(1,9):
            t=i/8
            pts.append(tuple((1-t)**2*start[k]+2*(1-t)*t*control[k]+t*t*end[k] for k in (0,1)))
        start=end
    return tuple(pts)
CAT_SHAPE=cat_outline()
def brand_svg():
    path='M '+' '.join(str(v*100) for v in CAT_START)
    for c,e in CAT_CURVES:
        path+=' Q '+' '.join(format(v*100,'.3f') for v in (*c,*e))
    return '<svg class="brand" viewBox="0 0 100 100" aria-hidden="true"><rect width="100" height="100" rx="25" fill="#7950cb"/><path d="'+path+' Z" fill="#faf6ff"/><rect x="30" y="43" width="18" height="13" rx="5" fill="#35264e"/><rect x="52" y="43" width="18" height="13" rx="5" fill="#35264e"/><path d="M47 48Q50 46 53 48" fill="none" stroke="#35264e" stroke-width="3" stroke-linecap="round"/><path d="M35 47h8m14 0h8" stroke="#c6a9ff" stroke-width="2.5" stroke-linecap="round"/><path d="M47 61q3 3 6 0" fill="none" stroke="#7950cb" stroke-width="2.5" stroke-linecap="round"/></svg>'
def inside_polygon(x,y,points):
    inside=False
    a=points[-1]
    for b in points:
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
            inside=not inside
        a=b
    return inside
@lru_cache(maxsize=2)
def app_icon(size):
    import struct,zlib
    if size not in (192,512): raise ValueError('Unsupported icon size')
    def chunk(name,data):
        return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)
    # Supersample edges; cache the two fixed PNGs for repeat requests.
    rows=[]
    for y in range(size):
        row=bytearray(b'\0')
        for x in range(size):
            c=[0,0,0]
            for dx,dy in ((.25,.25),(.75,.25),(.25,.75),(.75,.75)):
                px,py=(x+dx)/size,(y+dy)/size
                color=(121,80,203)
                if .23<=px<=.77 and .23<=py<=.74 and inside_polygon(px,py,CAT_SHAPE):
                    color=(250,246,255)
                    # Dark visor, interrupted by a narrow light bridge.
                    for cx in (.39,.61):
                        dx=max(abs(px-cx)-.04,0);dy=max(abs(py-.495)-.015,0)
                        if dx*dx+dy*dy<=.05**2: color=(53,38,78)
                        if abs(px-cx)<=.04 and abs(py-.47)<=.012: color=(198,169,255)
                    if .47<=px<=.53 and .465<=py<=.495: color=(53,38,78)
                for k in range(3): c[k]+=color[k]
            row.extend(v//4 for v in c)
        rows.append(row)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows)))+chunk(b'IEND',b'')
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
def page(csrf,message='',nonce=''):
    e=html.escape
    def button(uid,action,label):
        return '<form method="post" action="/"'+(' class="delete-form"' if action=='delete' else '')+'><input type="hidden" name="csrf" value="'+csrf+'"><input type="hidden" name="id" value="'+uid+'"><button name="action" value="'+action+'">'+label+'</button></form>'
    d=diagnostic()
    stats=read_stats() if d['vpn_active'] else None
    reserve=reserve_snapshot()
    room=read_reserve_room()
    labels,default=transport_values(stats,d['vpn_active'],reserve)
    usable=ready(d)
    doc=load() if usable else None
    now=time.time()
    history_pair=history_values(history_summary(now),now)
    ktalk_history_pair=history_values(history_summary(now,'ktalk'),now,'ktalk')
    activity=recent_activity(now)
    s='<header>'+brand_svg()+'<div class="header-title"><h1>Обходус Manager</h1></div><button type="button" id="theme-toggle" class="theme-toggle" aria-label="Переключить тему" title="Переключить тему">'+ui_icon('sun')+'</button></header>'
    if message: s+='<section role="alert">'+e(message)+'</section>'
    s+=billing_banner()
    s+='<p id="live-status" class="muted live-status" role="status"></p><div data-screen="home">'+home_billing_panel()+dashboard(doc,stats,d,lambda:activity,reserve)
    s+=home_traffic_panel(stats,reserve,history_pair,ktalk_history_pair)+'</div><div data-screen="access" id="access">'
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
        # The expandable first row retains the manual sync action and full
        # details; the two compact rows report room and key status separately.
        s+='<section class="sync carrier-status-card"><details'+('' if ok else ' open')+'><summary><span class="carrier-title">МТС Линк</span><span class="carrier-readings"><strong data-live="state" class="'+primary_state_class(stats,d['vpn_active'])+'">'+e(primary_state(stats,d['vpn_active']))+'</strong><small class="'+('good' if ok else 'warn')+'">'+('Ключи подтверждены' if ok else 'Ключи не подтверждены')+'</small></span></summary>'
        if ok:
            res=rec['result']; s+='<p class="sync-detail">Ключей: '+str(res['count'])+' · закрыто сессий при последнем обновлении: '+str(res['closed'])+'</p>'
        else:
            s+='<p class="warn sync-detail">Синхронизация не подтверждена · изменения приостановлены</p>'
        s+=button('','sync','Синхронизировать ключи')+'</details><div class="carrier-status-row"><span class="carrier-title">Контур.Толк</span><span class="carrier-readings"><strong data-live="ktalk_state" class="'+reserve_state_class(reserve)+'">'+e(reserve_label(reserve))+'</strong><small data-live="ktalk_sync_short" class="'+reserve_sync_class(reserve)+'">'+e(reserve_sync_short(reserve))+'</small></span><i class="carrier-row-spacer" aria-hidden="true"></i></div></section>'
        if ok:
            s+='<section class="create-user"><details><summary>'+ui_icon('plus')+'<span>Добавить пользователя</span></summary><form method="post" action="/" id="create-carrier"><input type="hidden" name="csrf" value="'+csrf+'"><input type="hidden" name="id" value="'+uuid.uuid4().hex+'"><input name="name" maxlength="80" required placeholder="Имя пользователя"><small class="muted">Один ключ · МТС Линк и Контур.Толк</small><div class="create-carrier-actions"><button name="action" value="create_bundle" aria-label="Создать ключ"'+('' if bundle_ready else ' disabled')+'>'+ui_icon('plus')+' <span>Создать ключ</span></button></div>'+('' if bundle_ready else '<small class="warn">Настройте обе комнаты, чтобы создать единый ключ.</small>')+'<small id="create-copy-status" aria-live="polite"></small><input type="text" id="create-copy-fallback" hidden readonly aria-label="Созданная ссылка"><button type="button" id="create-copy-again" hidden>Копировать ссылку</button></form></details></section>'
        recent=activity
        history=personal_values(doc,now)
        khistory=personal_values(doc,now,'ktalk')
        for u in doc['users']:
            amount=traffic_total(stats['keys'].get(key_id(u['key']))) if stats else None
            kstats=reserve['stats']
            kamount=key_traffic(kstats,key_id(u['key']))
            label='Владелец' if u['owner'] else 'Доступ открыт' if u['active'] else 'Заблокирован'
            transport=labels.get(key_id(u['key']),default)
            transport_line=('<small data-transport="'+key_id(u['key'])+'" class="'+('good session-on' if transport.startswith('Онлайн') else 'muted')+'">'+e(transport)+'</small>')
            s+='<section class="user"><details><summary><span class="avatar">'+ui_icon('access')+'</span><span class="username"><b>'+e(u['name'])+'</b><small class="'+('muted' if u['active'] else 'blocked')+'">'+label+'</small><small class="'+('good session-on' if u['active'] and recent is not None and key_id(u['key']) in recent else 'muted')+'"'+(' data-activity="'+key_id(u['key'])+'"' if u['active'] else '')+'>'+('Недавний трафик МТС' if u['active'] and recent is not None and key_id(u['key']) in recent else 'Нет данных' if u['active'] and recent is None else 'Нет недавнего трафика МТС' if u['active'] else 'Ключ отозван')+'</small>'+transport_line+'</span><span class="user-traffic"><small>МТС</small><span data-user="'+key_id(u['key'])+'">'+byte_label(amount)+'</span><small>Толк</small><span data-ktalk-user="'+key_id(u['key'])+'">'+byte_label(kamount)+'</span></span><span class="user-chevron">'+ui_icon('chevron')+'</span></summary><small class="muted carrier-history-title">МТС Линк</small><div class="metrics triple user-history">'+''.join(metric(label,history.get('user_'+key_id(u['key'])+'_'+str(n),'—'),live='user_'+key_id(u['key'])+'_'+str(n)) for n,label in ((1,'Сегодня'),(7,'7 дней'),(30,'30 дней')))+'</div><small class="muted carrier-history-title">Контур.Толк</small><div class="metrics triple user-history">'+''.join(metric(label,khistory.get('ktalk_user_'+key_id(u['key'])+'_'+str(n),'—'),live='ktalk_user_'+key_id(u['key'])+'_'+str(n)) for n,label in ((1,'Сегодня'),(7,'7 дней'),(30,'30 дней')))+'</div><details class="key-details"><summary>Сведения о ключе</summary><p class="muted">UTC · история текущего ключа. Суммы рядом с именем — с запуска ядра; — нет данных.</p><small>Отпечаток: '+key_id(u['key'])+'</small></details>'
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
    s+='</div><div data-screen="traffic" id="traffic"><section><h2>Статистика · МТС Линк</h2>'
    s+='<div class="metrics">'+metric('Отправлено',byte_label(stats['total']['up'] if stats else None),live='up')+metric('Получено',byte_label(stats['total']['down'] if stats else None),live='down')+'</div><small class="stat-caption">С запуска ядра · завершённые потоки, направления относительно клиента.</small>'
    s+=history_panel(history_pair)+'</section><section><h2>Контур.Толк · с запуска ядра</h2><div class="metrics">'+metric('Отправлено',byte_label(reserve['stats']['total']['up'] if reserve['stats'] else None),live='ktalk_up')+metric('Получено',byte_label(reserve['stats']['total']['down'] if reserve['stats'] else None),live='ktalk_down')+'</div><small class="stat-caption">Завершённые потоки, направления относительно клиента.</small>'+history_panel(ktalk_history_pair,'ktalk')+'</section><section>'+network_panel(csrf)+'</section></div><div data-screen="system">'+resource_panel(server_resources())+billing_panel(csrf)+updates_panel(button)
    s+=alerts_panel()
    s+='<section class="appearance"><h2>Оформление</h2><div class="theme-options" role="group" aria-label="Тема оформления"><button type="button" data-theme-choice="system" aria-pressed="false">Системная</button><button type="button" data-theme-choice="light" aria-pressed="false">Светлая</button><button type="button" data-theme-choice="dark" aria-pressed="false">Тёмная</button></div></section>'
    s+='<section><details><summary>Диагностика</summary><p class="muted">Manager 1.3.5 · МТС Линк / Контур.Толк</p><p class="muted">Load average — средняя нагрузка, не процент CPU.</p><p>VPN: '+('запущен' if d['vpn_active'] else 'остановлен')+'</p><p>Старый менеджер: '+('запущен' if d['old_manager_active'] else 'остановлен')+'</p></details></section></div>'
    s+='<nav aria-label="Разделы">'+''.join('<a href="#'+k+'">'+ui_icon(k)+'<small>'+label+'</small></a>' for k,label in (('home','Главная'),('access','Доступ'),('traffic','Статистика'),('system','Система')))+'</nav>'
    return '<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><meta name="theme-color" content="#1a1a1a"><meta name="apple-mobile-web-app-capable" content="yes"><link rel="manifest" href="/?view=manifest" crossorigin="use-credentials"><link rel="apple-touch-icon" href="/?view=icon192"><link rel="icon" href="/?view=icon192"><title>Обходус Manager</title><style>body{background:#121015;color:#f5efff;font:16px system-ui;margin:auto;max-width:760px;padding:20px}section{border:1px solid #393244;background:#201b28;border-radius:16px;padding:16px;margin:12px 0}h1{font-size:28px}h2{font-size:18px}.muted{color:#bcb1c8}input,button{background:#2e2639;color:inherit;padding:12px;border:1px solid #675477;border-radius:9px;font:inherit;max-width:100%;box-sizing:border-box}button{background:#d0b4ff;color:#241637;cursor:pointer}form{display:flex;flex-wrap:wrap;gap:8px}.actions{display:flex;flex-wrap:wrap;gap:8px}.link{width:100%;font-size:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}.metrics{display:grid;grid-template-columns:1fr 1fr;gap:10px}.metrics section{margin:0}.metrics h2{font-size:30px;margin:6px 0}a{color:#d0b4ff}.good{color:#b4ed9a}.warn{color:#ffd08c}small{color:#bcb1c8}.copy{margin:8px 0}.copy-status{display:block}button[value=delete]{background:#462b3d;color:#ffd2df}summary{cursor:pointer;padding:10px 0}main{padding-bottom:92px}body{max-width:920px;background:#1a1a1a;padding:20px;scroll-behavior:smooth}header{display:flex;align-items:center;gap:12px;margin:12px 0 24px}header h1{margin:0;font-size:clamp(22px,5vw,30px)}header p{margin:4px 0}.brand,.avatar{display:grid;place-items:center;flex:none;border-radius:13px;background:#322846;color:#cfb7ff;width:44px;height:44px;font-size:26px}.brand{background:#8250dc;color:white}.tile{background:#25212d;border-radius:14px;padding:15px;min-width:0}.tile strong{display:block;font-size:clamp(18px,4vw,27px);margin-top:12px;overflow-wrap:anywhere}.history-bars{margin:18px 0}.history-row{display:grid;grid-template-columns:48px 1fr 76px;align-items:center;gap:8px;margin:9px 0}.history-row small:last-child{text-align:right}.history-track{height:8px;background:#30283e;border-radius:8px;overflow:hidden}.history-track i{display:block;height:100%;background:#cdb3ff;border-radius:8px}.user{padding:10px 12px}.user>details>summary{display:flex;list-style:none;align-items:center;gap:12px}.username{flex:1;min-width:0;overflow-wrap:anywhere}.username small{display:block;margin-top:5px}.blocked{color:#ed9999}.session-on:before,.session-off:before{content:"";display:inline-block;width:7px;height:7px;margin-right:6px;border-radius:50%;background:currentColor}nav{position:fixed;bottom:0;left:50%;transform:translateX(-50%);width:min(100%,960px);box-sizing:border-box;display:flex;justify-content:space-around;background:#202020;border-top:1px solid #393244;padding:10px 4px max(12px,env(safe-area-inset-bottom));z-index:2}nav a{text-decoration:none;text-align:center;font-size:24px;min-width:64px}nav small{display:block;font-size:12px}section{scroll-margin-top:16px}button:disabled{opacity:.55}button[name=action]{min-height:44px}@media(min-width:700px){.metrics{grid-template-columns:repeat(4,1fr)}section .metrics{grid-template-columns:repeat(2,1fr)}}[hidden]{display:none!important}*{box-sizing:border-box}body{padding-left:max(16px,env(safe-area-inset-left));padding-right:max(16px,env(safe-area-inset-right));padding-top:max(12px,env(safe-area-inset-top))}main{padding-bottom:calc(92px + env(safe-area-inset-bottom))}button:focus-visible,a:focus-visible,summary:focus-visible,input:focus-visible{outline:2px solid #cdb3ff;outline-offset:3px}nav a[aria-current]{color:#fff}nav a{min-height:44px;display:grid;align-content:center}input[name=name]{flex:1;min-width:0}form input[type=hidden]{display:none}.user>details>summary>span{min-width:0}.user>details>summary>span:last-child{flex:none}@media(max-width:380px){.tile{padding:10px}.user>details>summary{gap:7px}.avatar{width:34px;height:34px}section{padding:12px}}@media(prefers-reduced-motion:reduce){body{scroll-behavior:auto}}.live-status{font-size:12px;margin:0 0 16px}.overview .tile{padding:10px 0;background:none}.sync{padding:4px 14px}.sync summary{font-size:14px}header{margin-bottom:16px}nav a[aria-current]{background:#352945;border-radius:12px;color:#e3d3ff}nav a{flex:1;padding:4px}nav{gap:4px;padding-left:8px;padding-right:8px}.user{margin:8px 0}.username small{font-size:12px}.tile{padding:12px}.tile strong{margin-top:7px}h2 small{font-weight:400;margin-left:8px}main{max-width:760px;margin:auto}.metrics.triple{grid-template-columns:repeat(3,minmax(0,1fr))}.metrics.triple .tile{padding:9px}.metrics.triple .tile strong{font-size:clamp(14px,3.8vw,22px)}.metrics.triple .tile small{font-size:11px}.stat-group,.budget{margin-top:16px;border-top:1px solid #393244;padding-top:12px}.budget form{margin-top:12px}.history-row{margin:6px 0}.history-bars{margin:12px 0}section p{font-size:14px;line-height:1.45}section summary{min-height:36px}header h1{font-size:clamp(20px,5vw,27px)}.username small{line-height:1.35}.billing-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:12px}.billing-head h2{margin:0 0 3px}.billing-mark{color:#cdb3ff;font-size:23px}.billing-pay{display:flex;align-items:center;justify-content:space-between;background:#d0b4ff;color:#241637;border-radius:10px;padding:12px 14px;min-height:44px;text-decoration:none;font-weight:600}.billing-settings{margin-top:12px}.billing-settings form{display:grid;grid-template-columns:1fr;gap:10px}.billing-settings label{display:grid;gap:4px;font-size:13px;color:#bcb1c8}.billing-settings input{width:100%;min-width:0}.billing-settings summary{font-size:14px}.home-billing{display:flex;align-items:center;justify-content:space-between;text-decoration:none;padding:14px 4px;min-height:44px}.quick-copy{display:grid;gap:4px;padding-top:5px;border-top:1px solid #393244}.quick-copy .copy{margin:4px 0;min-height:44px;background:#352945;color:#e3d3ff;border-color:#554363}.copy-status:empty{display:none}.create-user{padding:5px 14px}.create-user summary{color:#d0b4ff;font-weight:600}.create-user form{padding-bottom:10px}.user-history{margin-top:8px}.key-details{margin-bottom:10px}.key-details summary{font-size:13px;color:#bcb1c8}.actions button{font-size:14px}.user>details>summary>span[data-user]{font-variant-numeric:tabular-nums;white-space:nowrap;font-size:14px}.user>details[open]>summary>span:last-child{transform:rotate(90deg)}/* 1.1.1: one affordance per control; keep 44px interactive targets. */ body{background:#1a1a1a;padding-top:max(8px,env(safe-area-inset-top))} header{gap:10px;margin:6px 0 10px}header h1{font-size:clamp(20px,5vw,25px)}header p{font-size:12px;margin:2px 0}.brand{width:40px;height:40px;border-radius:12px} h2{font-size:17px;margin:0 0 10px}section{margin:8px 0;padding:12px;border-color:#393244;border-radius:14px}section p{margin:8px 0;font-size:13px}.live-status{margin:0 0 10px} .metrics{gap:8px}.tile{padding:10px;border-radius:11px}.tile strong{margin-top:5px}.overview .tile{padding:2px 0}.overview h2{margin-bottom:3px}.overview p{margin-bottom:0} summary{list-style:none;display:flex;align-items:center;gap:8px;min-height:44px;padding:8px 0}summary::-webkit-details-marker{display:none}summary::marker{content:""}summary::after{content:"";width:7px;height:7px;border-right:1.6px solid currentColor;border-bottom:1.6px solid currentColor;transform:rotate(-45deg);margin:0 3px 0 auto;flex:none;opacity:.65}details[open]>summary::after{transform:rotate(45deg)}.create-user summary::after,.user>details>summary::after{display:none}.create-user summary .ui-icon{transition:transform .15s}.create-user details[open]>summary .ui-icon{transform:rotate(45deg)} .ui-icon{width:20px;height:20px;flex:none;vertical-align:middle}.create-user{padding:0 12px}.create-user summary{justify-content:flex-start}.create-user form{padding-bottom:10px}.sync{padding:0 12px} .user{padding:6px 10px;margin:6px 0}.user>details>summary{gap:9px;padding:6px 0;min-height:48px}.avatar{width:34px;height:34px;border-radius:10px}.avatar .ui-icon{width:18px;height:18px}.username small{margin-top:3px}.user-chevron{display:grid;place-items:center;opacity:.65}.user-chevron .ui-icon{width:16px;height:16px}.user>details[open]>summary>.user-chevron{transform:rotate(90deg)} .quick-copy{border:0;padding:0;gap:2px}.quick-copy .copy{display:flex;align-items:center;justify-content:center;gap:7px;margin:2px 0 4px;min-height:44px;padding:8px;background:#30263e;border:0}.quick-copy .copy .ui-icon{width:17px;height:17px}.user-history{margin-top:4px}.key-details{margin:0 0 6px}.key-details summary{min-height:44px}.actions{gap:6px}.actions button{padding:8px 10px} .stat-group,.budget{border:0;padding-top:0;margin-top:12px}.history-bars{margin:8px 0}.history-row{margin:5px 0}.billing-head{margin-bottom:8px}.billing-settings{margin-top:4px}.home-billing{padding:8px 4px} nav{border-top:0;background:#222025;box-shadow:0 -1px 0 #343039;padding:6px 8px max(6px,env(safe-area-inset-bottom))}nav a{font-size:14px;min-height:48px;min-width:0;justify-items:center;gap:3px}nav a .ui-icon{width:21px;height:21px}nav small{font-size:11px}nav a[aria-current] small{color:#e3d3ff}main{padding-bottom:calc(76px + env(safe-area-inset-bottom))} @media(prefers-reduced-motion:reduce){.create-user summary .ui-icon{transition:none}}/* 1.1.2 final visual rhythm */ :root{--surface:#242128;--edge:#39343f;--space:12px;--radius:14px;--control:48px}body{background:#1a191c;padding-left:max(16px,env(safe-area-inset-left));padding-right:max(16px,env(safe-area-inset-right))}header{margin:8px 0 12px}.brand{width:44px;height:44px;background:none;border-radius:11px}section{background:var(--surface);border:1px solid var(--edge);border-radius:var(--radius);padding:var(--space);margin:10px 0}section h2{margin:0 0 10px}.metrics,.metrics.triple{gap:8px;align-items:stretch}.metrics.duo{grid-template-columns:repeat(2,minmax(0,1fr))}.tile{display:flex;flex-direction:column;justify-content:space-between;min-height:76px;background:#302a37;border-radius:11px;padding:12px}.tile small{font-size:12px;line-height:1.3}.tile strong{font-size:clamp(16px,4.1vw,22px);line-height:1.2}.metrics.triple .tile{min-height:72px;padding:10px}.overview .tile{min-height:0;background:none}.sync,.create-user{padding:0 12px;margin:8px 0}.sync>details>summary,.create-user>details>summary{min-height:var(--control);padding:0;gap:8px;font-size:14px;font-weight:600;line-height:1.35}.sync>details>summary::after{margin-right:4px}.create-user>details>summary span{flex:1}.create-user>details[open] form,.sync>details[open] form{padding-bottom:12px}.create-user input,.create-user button{min-height:var(--control)}.user{padding:8px 12px;margin:8px 0}.user>details>summary{min-height:52px;padding:6px 0}.user .avatar{background:#393044}.quick-copy .copy{margin:4px 0 0;min-height:var(--control);border-radius:11px}.actions{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px}.actions form,.actions button{width:100%;min-height:var(--control)}.actions button{margin:0}.billing-pay{min-height:var(--control);border-radius:11px}.billing-note{font-size:12px!important;margin-bottom:0}.payment-alert{margin:0 0 12px;background:#40252f;border:1px solid #774452;border-radius:12px}.payment-alert a{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px;color:#ffd2d9;min-height:48px;font-size:14px;text-decoration:none}.payment-cta{flex:none;font-weight:600}.payment-alert[hidden]{display:none!important}.live-status{margin:0 0 8px}nav a{min-height:48px}.home-billing{min-height:48px;padding:10px 12px;background:var(--surface);border-radius:var(--radius);margin:10px 0}.billing-head{margin:0}.billing-head h2{margin:0 0 10px}@media(max-width:360px){.metrics.triple .tile{padding:8px}.metrics.triple .tile strong{font-size:14px}.user>details>summary{gap:6px}}.home-payment{display:flex;align-items:center;justify-content:space-between;gap:12px;background:var(--surface);border:1px solid var(--edge);border-radius:var(--radius);padding:12px;margin:10px 0;text-decoration:none;color:#f5efff;min-height:88px}.payment-info{display:grid;gap:4px;min-width:0}.payment-info strong{font-size:clamp(18px,4.8vw,22px);line-height:1.2}.payment-info small{font-size:12px;line-height:1.3}.home-payment-link{flex:none;font-size:13px;font-weight:600;color:#d0b4ff}.home-payment.payment-soon{background:#40252f;border-color:#774452}.payment-soon strong,.payment-soon .home-payment-link{color:#ffd2d9}/* 1.1.4 semantic appearance */ :root{color-scheme:dark;--page:#1a191c;--surface:#242128;--edge:#39343f;--tile:#302a37;--ink:#f5efff;--muted:#bcb1c8;--accent:#d0b4ff;--control-bg:#2e2639;--control-edge:#675477;--primary:#d0b4ff;--primary-ink:#241637;--soft:#30263e;--soft-ink:#e3d3ff;--nav:#222025;--nav-active:#352945;--good:#b4ed9a;--warn:#ffd08c;--blocked:#ed9999;--danger-bg:#462b3d;--danger-ink:#ffd2df;--track:#30283e;--bar:#cdb3ff;--focus:#cdb3ff;}@media(prefers-color-scheme:light){:root:not([data-theme]){color-scheme:light;--page:#f3f2f5;--surface:#ffffff;--edge:#dedbe4;--tile:#efedf3;--ink:#25222c;--muted:#625c6b;--accent:#6440ad;--control-bg:#f0edf5;--control-edge:#cbc3d8;--primary:#d9c7ff;--primary-ink:#302047;--soft:#ece4fb;--soft-ink:#51348a;--nav:#ffffff;--nav-active:#e9dffb;--good:#35651d;--warn:#8b4e00;--blocked:#a3283d;--danger-bg:#fbe5e9;--danger-ink:#922a3f;--track:#e2dce9;--bar:#8256cf;--focus:#7045ba;}}:root[data-theme=light]{color-scheme:light;--page:#f3f2f5;--surface:#ffffff;--edge:#dedbe4;--tile:#efedf3;--ink:#25222c;--muted:#625c6b;--accent:#6440ad;--control-bg:#f0edf5;--control-edge:#cbc3d8;--primary:#d9c7ff;--primary-ink:#302047;--soft:#ece4fb;--soft-ink:#51348a;--nav:#ffffff;--nav-active:#e9dffb;--good:#35651d;--warn:#8b4e00;--blocked:#a3283d;--danger-bg:#fbe5e9;--danger-ink:#922a3f;--track:#e2dce9;--bar:#8256cf;--focus:#7045ba;}html,body{background:var(--page);color:var(--ink)}section{background:var(--surface);border-color:var(--edge)}.tile{background:var(--tile)}.overview .tile{background:none}.muted,small,.username small.muted,.key-details summary{color:var(--muted)}a,.create-user summary{color:var(--accent)}input,select{background:var(--control-bg);border-color:var(--control-edge);color:var(--ink)}input::placeholder{color:var(--muted);opacity:1}button,.billing-pay{background:var(--primary);border-color:var(--control-edge);color:var(--primary-ink)}.quick-copy .copy,.user .avatar{background:var(--soft);color:var(--soft-ink)}button[value=delete]{background:var(--danger-bg);color:var(--danger-ink)}.good{color:var(--good)}.warn{color:var(--warn)}.blocked{color:var(--blocked)}.history-track{background:var(--track)}.history-track i{background:var(--bar)}nav{background:var(--nav);box-shadow:0 -1px 0 var(--edge)}nav a{color:var(--muted)}nav a[aria-current]{background:var(--nav-active);color:var(--soft-ink)}nav a[aria-current] small{color:var(--soft-ink)}button:focus-visible,a:focus-visible,summary:focus-visible,input:focus-visible{outline-color:var(--focus)}.header-title{flex:1;min-width:0}.theme-toggle{flex:none;display:grid;place-items:center;width:44px;height:44px;padding:0;background:var(--surface);color:var(--ink);border:1px solid var(--edge);border-radius:12px}.theme-options{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px;background:var(--tile);border-radius:12px;padding:4px}.theme-options button{min-width:0;min-height:44px;border:0;border-radius:9px;padding:6px 2px;background:transparent;color:var(--muted);font-size:13px}.theme-options button[aria-pressed=true]{background:var(--surface);color:var(--ink);box-shadow:0 1px 3px #0002;font-weight:600}.home-payment{background:#c9f36b;color:#24320f;border-color:#c9f36b;padding:15px;min-height:102px;margin:0 0 12px}.payment-info strong{font-size:clamp(25px,6.6vw,32px);font-weight:750;letter-spacing:-.025em;line-height:1.12}.payment-info small{color:#394b1b;font-size:12px}.home-payment-link{color:#24320f;background:#24320f12;border-radius:9px;padding:10px 12px}.home-payment.payment-soon{background:#ffe0e4;color:#821e34;border-color:#edb3bf}.payment-soon strong,.payment-soon .home-payment-link{color:#821e34}.payment-soon .payment-info small{color:#793448}.payment-soon .home-payment-link{background:#821e3410}.payment-alert{background:#40252f;border-color:#774452}.payment-alert a{color:#ffd2d9}:root[data-theme=light] .payment-alert{background:#ffe0e4;border-color:#edb3bf}:root[data-theme=light] .payment-alert a{color:#821e34}@media(max-width:360px){.home-payment{gap:7px;padding:12px}.home-payment-link{padding:9px 7px}.payment-info strong{font-size:24px}.header-title h1{font-size:18px}}/* 1.2.0 release design system */ :root{--surface:#242228;--tile:#2e2b33;--edge:#39363f;--lime-state:#c9f36b;--nav-glass:rgba(36,34,40,.94);--nav-shadow:0 6px 26px #0005;--active-border:#64547d}:root[data-theme=light]{--surface:#fff;--tile:#f3f2f5;--edge:#e0dee5;--lime-state:#526e16;--nav-glass:rgba(255,255,255,.94);--nav-shadow:0 6px 24px #30204718;--active-border:#d5c6ef}@media(prefers-color-scheme:light){:root:not([data-theme]){--surface:#fff;--tile:#f3f2f5;--edge:#e0dee5;--lime-state:#526e16;--nav-glass:rgba(255,255,255,.94);--nav-shadow:0 6px 24px #30204718;--active-border:#d5c6ef}}header{margin:8px 0 16px}.header-title h1{font-size:clamp(20px,5vw,25px);letter-spacing:-.035em}.live-status:empty{display:none}.live-status:not(:empty){padding:8px 10px;margin-bottom:10px;border:1px solid var(--edge);border-radius:10px;background:var(--surface)}section{padding:14px;margin:10px 0;border-radius:16px;border:1px solid var(--edge)}#home .tile{background:var(--surface);border:1px solid var(--edge);border-radius:16px;min-height:84px;padding:13px}#home{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}#home .tile strong{font-size:clamp(17px,4.2vw,24px);letter-spacing:-.02em}#home [data-live=state].good{color:var(--lime-state)}.today-card{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:100px;margin:10px 0}.today-card small{display:block;font-size:12px;line-height:1.35}.today-card strong{display:block;font-variant-numeric:tabular-nums;letter-spacing:-.035em;margin-top:7px}.today-primary{min-width:0;flex:1}.today-primary strong{font-size:clamp(25px,6.6vw,34px);line-height:1.12;overflow-wrap:anywhere}.today-secondary{flex:none;padding-left:13px;border-left:1px solid var(--edge);max-width:43%}.today-secondary strong{font-size:clamp(16px,4.5vw,22px);overflow-wrap:anywhere}.home-payment{background:linear-gradient(115deg,#465f13,#53701c);border-color:#688a24;color:#fff;box-shadow:inset 0 3px 0 #c9f36b;padding:15px;margin-bottom:10px;border-radius:16px}.home-payment .payment-info small,.home-payment .payment-info strong,.home-payment .home-payment-link{color:#fff}.home-payment .home-payment-link{background:#ffffff20;border:1px solid #ffffff36}.home-payment.payment-soon{background:#842b40;color:#fff;border-color:#a44c60;box-shadow:inset 0 3px 0 #ffc1cc}.home-payment.payment-soon .payment-info small,.home-payment.payment-soon .payment-info strong,.home-payment.payment-soon .home-payment-link{color:#fff}.screen-info{margin-top:5px}.screen-info>summary{min-height:36px;font-size:12px;color:var(--muted);padding:4px 0}.screen-info>p{font-size:12px}.stat-caption{display:block;margin:7px 0 14px}.stat-group{margin-top:14px}.history-row{margin:5px 0}.sync,.create-user{padding:0 14px}.user{padding:10px 14px;margin:8px 0}.username small{margin-top:2px}.quick-copy .copy{min-height:44px;font-size:14px;background:var(--tile);color:var(--accent);border:1px solid var(--edge)}.user .avatar{background:var(--tile);color:var(--accent)}.metrics .tile{border:1px solid var(--edge)}.billing-pay{justify-content:center}.billing .tile{min-height:72px}nav{bottom:max(8px,env(safe-area-inset-bottom));width:min(calc(100% - 24px),736px);padding:5px;gap:4px;border:1px solid var(--edge);border-radius:22px;background:var(--nav);box-shadow:var(--nav-shadow)}@supports ((backdrop-filter:blur(8px)) or (-webkit-backdrop-filter:blur(8px))){nav{background:var(--nav-glass);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}}nav a{min-height:51px;border-radius:16px;padding:5px 2px;gap:4px}nav a[aria-current]{background:var(--nav-active);border-radius:16px;box-shadow:inset 0 0 0 1px var(--active-border)}nav small{font-size:11px}main{padding-bottom:calc(90px + env(safe-area-inset-bottom))}@media(max-width:360px){.today-card{padding:12px;gap:8px}.today-secondary{padding-left:9px}#home .tile{padding:10px}.home-payment{padding:12px}}@media(prefers-reduced-transparency:reduce){nav{backdrop-filter:none;-webkit-backdrop-filter:none;background:var(--nav)}}:root[data-active-screen=home] .payment-alert{display:none!important}.home-payment:focus-visible{outline-offset:3px}.home-payment .home-payment-link{background:#ffffff12}.home-payment.payment-soon .home-payment-link{background:#ffffff12}/* 1.2.1 brand and navigation refinements */.home-payment{background:#c9f36b;color:#24320f;border:0;box-shadow:none}.home-payment .payment-info small{color:#394b1b}.home-payment .payment-info strong,.home-payment .home-payment-link{color:#24320f}.home-payment .home-payment-link{background:#b4db5c;border:0}.home-payment.payment-soon{background:#ffe0e4;color:#821e34;border:0;box-shadow:none}.home-payment.payment-soon .payment-info small,.home-payment.payment-soon .payment-info strong,.home-payment.payment-soon .home-payment-link{color:#821e34}.home-payment.payment-soon .home-payment-link{background:#821e3410}#home [data-live=state].good{display:inline-block;align-self:flex-start;background:#c9f36b;color:#24320f;border-radius:8px;padding:4px 7px;font-size:clamp(14px,3.8vw,20px);line-height:1.2;overflow-wrap:normal}nav a{-webkit-tap-highlight-color:transparent;touch-action:manipulation}html{scroll-behavior:auto}body{scroll-behavior:auto}main>div[data-screen][hidden]{display:none!important}.user [data-user]{font-weight:600}.today-card{min-height:94px}.today-secondary{border-left:0;padding-left:8px}.screen-info>summary{min-height:36px}@media(max-width:360px){#home [data-live=state].good{font-size:13px;padding:4px 5px}}/* 1.2.5 final brand */.home-payment .payment-info small,.home-payment .payment-info strong,.home-payment .home-payment-link{color:#202c24}.home-payment .home-payment-link{background:#a5cd47;border:0}.home-payment .payment-info small,.home-payment .payment-info strong,.home-payment .home-payment-link{text-shadow:none}.home-payment.payment-soon .payment-info small,.home-payment.payment-soon .payment-info strong,.home-payment.payment-soon .home-payment-link{color:#821e34;text-shadow:none}.home-payment.payment-soon .home-payment-link{background:#821e3410}#home [data-live=state].good{display:block;align-self:auto;background:none;color:#b1e54b;border-radius:0;padding:0;font-size:clamp(15px,4vw,21px);line-height:1.2} :root[data-theme=light] #home [data-live=state].good{text-shadow:none}@media(prefers-color-scheme:light){:root:not([data-theme]) #home [data-live=state].good{text-shadow:none}}.renew-form{margin-top:8px}.renew-form button{width:100%;min-height:44px;background:var(--tile);color:var(--accent);border:1px solid var(--edge);border-radius:11px;font-size:14px}.billing{padding-bottom:14px}#create-carrier{display:grid;grid-template-columns:minmax(0,1fr);gap:8px}#create-carrier input{min-width:0;width:100%}.create-carrier-actions{display:grid;grid-template-columns:minmax(0,1fr);gap:7px}.create-carrier-actions button{width:100%;min-width:0;min-height:44px;display:flex;align-items:center;justify-content:center;gap:6px;padding:8px 5px;line-height:1.15;font-size:13px;border:0;border-radius:11px;white-space:normal}.create-carrier-actions button .ui-icon{width:16px;height:16px;flex:none}.carrier-status{overflow-wrap:anywhere}.username [data-transport]{overflow-wrap:anywhere;white-space:normal}.quick-copy .copy{width:100%;overflow-wrap:anywhere}.copy-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:7px;align-items:start}.copy-grid:has(>.quick-copy:only-child){grid-template-columns:1fr}.copy-grid .quick-copy{min-width:0}.copy-grid .copy{font-size:13px;min-width:0;min-height:44px;padding:8px 5px;gap:6px;line-height:1.15;border:0;border-radius:11px;width:100%;margin:0}.copy-grid .copy .ui-icon{width:16px;height:16px;flex:none}.copy-grid .copy-status{font-size:11px;overflow-wrap:anywhere}.copy-grid input{min-width:0;width:100%}.actions{grid-template-columns:repeat(2,minmax(0,1fr))}.actions .delete-form{grid-column:1/-1}.actions button{white-space:normal;overflow-wrap:anywhere;min-height:44px}.actions form{min-width:0}.user-traffic{display:grid;grid-template-columns:auto auto;gap:2px 6px;align-items:center;font-size:12px;white-space:nowrap;flex:none}.user-traffic small{font-size:10px}.carrier-history-title{display:block;margin:8px 0 2px}.user-history{margin-top:0}@media(max-width:360px){.user-traffic{font-size:11px;gap:2px 3px}.copy-grid .copy{font-size:12px}.actions button{font-size:12px;padding:7px 4px}}/* Compact carrier dashboard and access status card. */#home .tile:has([data-live=state]),#home .tile:has([data-live=ktalk_state]){padding-inline:8px}#home [data-live=state].good,#home [data-live=ktalk_state].good{display:block;align-self:auto;background:none;color:#b1e54b;text-shadow:none;border-radius:0;padding:0;font-size:clamp(11px,3.45vw,18px);line-height:1.2;letter-spacing:-.025em;white-space:nowrap;overflow-wrap:normal}#home [data-live=state]:not(.good),#home [data-live=ktalk_state]:not(.good){font-size:clamp(13px,3.8vw,20px);line-height:1.2}.home-traffic{margin:10px 0;padding:13px 12px}.home-traffic h2{margin:0 0 10px;font-size:16px;line-height:1.2}.home-traffic table{width:100%;border-collapse:collapse;table-layout:fixed;font-variant-numeric:tabular-nums}.home-traffic th,.home-traffic td{padding:9px 3px;text-align:right;vertical-align:middle;line-height:1.15}.home-traffic th:first-child{width:29%;text-align:left}.home-traffic thead th{padding-top:2px;color:var(--muted);font-size:11px;font-weight:500;vertical-align:bottom}.home-traffic thead small{display:block;font-size:9px;margin-top:1px}.home-traffic tbody th,.home-traffic tbody td{border-top:1px solid var(--edge)}.home-traffic tbody th{font-size:12px;font-weight:550;overflow-wrap:normal}.home-traffic td strong{font-size:clamp(12px,3.5vw,16px);font-weight:650;letter-spacing:-.035em;white-space:nowrap}.home-traffic .traffic-caption{display:block;margin:4px 3px 0;font-size:10px;line-height:1.3}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}.carrier-status-card{padding:4px 12px}.carrier-status-card>details>summary,.carrier-status-row{display:flex;align-items:center;gap:8px;min-height:44px;padding:8px 0;box-sizing:border-box;font-size:13px;line-height:1.2}.carrier-status-card>details>summary{min-height:44px;padding:8px 0}.carrier-status-row{border-top:1px solid var(--edge)}.carrier-title{font-weight:600;white-space:nowrap;flex:none}.carrier-readings{display:grid;min-width:0;flex:1;justify-items:end;gap:3px;text-align:right;font-size:12px;line-height:1.2}.carrier-readings strong{font-size:12px;font-weight:600;overflow-wrap:normal}.carrier-readings small{font-size:11px;line-height:1.2;overflow-wrap:normal}.carrier-row-spacer{width:10px;margin-right:4px;flex:none}.carrier-status-card>details>summary::after{margin-left:0;margin-right:4px}.carrier-status-card .sync-detail{margin:6px 0;font-size:12px;line-height:1.3}.carrier-status-card details form{margin-top:5px}.user>details>summary{gap:7px;padding:5px 0}.username small{margin-top:2px;line-height:1.25}.user .quick-copy .copy{margin:4px 0 0}@media(max-width:360px){.home-traffic{padding:11px 9px}.home-traffic th,.home-traffic td{padding:8px 2px}.home-traffic tbody th{font-size:11px}.home-traffic td strong{font-size:11px}.carrier-status-card{padding:3px 10px}.carrier-status-card>details>summary,.carrier-status-row{gap:5px}.carrier-readings strong{font-size:11px}.carrier-readings small{font-size:10px}.carrier-title{font-size:12px}}</style><main>'+s+'</main><script nonce="'+e(nonce,quote=True)+'">/* COPY_CONTROLLER_START */document.querySelectorAll(".copy").forEach(b=>b.addEventListener("click",async()=>{if(b.disabled)return;const p=b.parentElement;const i=p.querySelector("input");const t=p.querySelector(".copy-status");const csrf=document.querySelector("#create-carrier input[name=csrf]");b.disabled=true;i.value="";i.hidden=true;const result=fetch("/",{method:"POST",headers:{"Accept":"application/json","Content-Type":"application/x-www-form-urlencoded"},body:new URLSearchParams({action:"copy_bundle",id:b.dataset.copyId,csrf:csrf.value}),credentials:"same-origin",cache:"no-store"}).then(async r=>{if(!r.ok)throw Error("HTTP");const d=await r.json();if(typeof d.uri!=="string"||!d.uri.startsWith("olcrtc-bundle://v1?"))throw Error("URI");return d.uri});let clip=null;try{if(navigator.clipboard?.write&&typeof ClipboardItem!=="undefined")clip=navigator.clipboard.write([new ClipboardItem({"text/plain":result.then(v=>new Blob([v],{type:"text/plain"}))})]).then(()=>true,()=>false)}catch(err){}try{const uri=await result;i.value=uri;let ok=false;if(clip)ok=await clip;else{try{await navigator.clipboard.writeText(uri);ok=true}catch(err){}}if(ok){i.value="";i.hidden=true;t.textContent="Ключ скопирован"}else{i.hidden=false;i.focus();i.select();t.textContent="Выделено — скопируйте вручную"}}catch(e){t.textContent="Ключ недоступен. Проверьте подключение."}finally{b.disabled=false}}));/* COPY_CONTROLLER_END *//* CREATE_CONTROLLER_START */const cf=document.getElementById("create-carrier");if(cf){const ct=document.getElementById("create-copy-status"),ci=document.getElementById("create-copy-fallback"),cb=document.getElementById("create-copy-again"),buttons=Array.from(cf.querySelectorAll("button[name=action]")),enabled=buttons.map(b=>!b.disabled);let busy=false,created=false;const finish=()=>{ct.textContent="Ключ создан · ссылка скопирована";ci.hidden=true;cb.hidden=true;setTimeout(()=>{location.replace("/?created="+Date.now()+"#access")},900)};cb.addEventListener("click",async()=>{try{await navigator.clipboard.writeText(ci.value);finish()}catch(e){ci.hidden=false;ci.focus();ci.select();ct.textContent="Ключ создан · скопируйте вручную"}});cf.addEventListener("submit",async e=>{const b=e.submitter;if(!b||!buttons.includes(b))return;e.preventDefault();if(busy||created)return;busy=true;buttons.forEach(x=>x.disabled=true);ct.textContent="Создаём ключ…";const body=new URLSearchParams(new FormData(cf));body.set("action",b.value);const result=fetch("/",{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Accept":"application/json","Content-Type":"application/x-www-form-urlencoded"},body}).then(async r=>{const d=await r.json();if(!r.ok||typeof d.uri!=="string"||!d.uri.startsWith("olcrtc-bundle://v1?"))throw Error(d.error||"Создание не подтверждено");return d.uri});let clip=null;try{if(navigator.clipboard?.write&&typeof ClipboardItem!=="undefined")clip=navigator.clipboard.write([new ClipboardItem({"text/plain":result.then(v=>new Blob([v],{type:"text/plain"}))})]).then(()=>true,()=>false)}catch(err){}try{const uri=await result;created=true;ci.value=uri;let ok=false;if(clip)ok=await clip;else{try{await navigator.clipboard.writeText(uri);ok=true}catch(err){}}if(ok)finish();else{ct.textContent="Ключ создан · скопируйте ссылку";ci.hidden=false;ci.focus();ci.select();cb.hidden=false}}catch(err){ct.textContent="Создание не подтверждено. Проверьте синхронизацию и список пользователей.";buttons.forEach((x,i)=>x.disabled=!enabled[i])}finally{busy=false}})}/* CREATE_CONTROLLER_END */document.querySelectorAll("button[value=delete],button[value=rotate],button[value=block]").forEach(b=>b.addEventListener("click",e=>{if(!confirm("Подтвердить изменение доступа?"))e.preventDefault()}));document.querySelectorAll("form").forEach(f=>f.addEventListener("submit",e=>{if(e.defaultPrevented)return;const b=e.submitter;if(!b)return;if(b.value==="renew_billing"&&!confirm("Оплата уже выполнена? Перенести срок до "+b.dataset.renewTo+"?")){e.preventDefault();return}const h=document.createElement("input");h.type="hidden";h.name=b.name;h.value=b.value;f.appendChild(h);b.disabled=true;b.textContent="Выполняется…"}));/* NAV_REFRESH_START */let liveTimer=null,liveBusy=false,lastAttempt=null;const REFRESH_MS=60000,NAV_REFRESH_MS=10000;async function refreshLive(){if(document.hidden||liveBusy)return;clearTimeout(liveTimer);liveTimer=null;liveBusy=true;lastAttempt=Date.now();const status=document.getElementById("live-status");const ac=new AbortController();const timeout=setTimeout(()=>ac.abort(),5000);try{const r=await fetch("/?view=snapshot",{cache:"no-store",credentials:"same-origin",signal:ac.signal});if(!r.ok)throw Error("HTTP");const payload=await r.json();const d=payload.live,h=payload.history,b=payload.billing;if(b){const banner=document.getElementById("payment-alert");banner.hidden=!b.visible;document.getElementById("payment-alert-text").textContent=b.text;const bs=document.getElementById("billing-status");bs.textContent=b.text;bs.className=b.visible?"warn":"muted";const hp=document.getElementById("home-payment");hp.classList.toggle("payment-soon",b.visible);hp.href=b.url;document.getElementById("home-payment-text").textContent=b.text.replace("Оплата VPS через ","Через ");document.getElementById("home-payment-caption").textContent=b.caption;banner.querySelector("a").href=b.url;document.querySelectorAll("[data-live=billing_due]").forEach(n=>n.textContent=b.date||"—");const renew=document.getElementById("renew-billing");if(renew){renew.hidden=!b.renew_to;renew.querySelector("input[name=id]").value=b.due||"";renew.querySelector("button").dataset.renewTo=b.renew_to||""}}document.querySelectorAll("[data-live]").forEach(n=>{const k=n.dataset.live;if(k&&Object.hasOwn(d.values,k)){n.textContent=d.values[k];if(k==="state")n.className=d.healthy?"good":"warn";else if(k==="ktalk_state")n.className=d.ktalk_healthy?"good":"warn";else if(k==="ktalk_sync")n.className=d.values[k]==="Ключи синхронизированы"?"good":d.values[k]==="Ключи не совпадают"?"warn":"muted";else if(k==="ktalk_sync_short")n.className=d.values[k]==="Ключи подтверждены"?"good":d.values[k]==="Ключи не совпадают"?"warn":"muted"}else if(k&&Object.hasOwn(h.values,k))n.textContent=h.values[k]});document.querySelectorAll("[data-user]").forEach(n=>{n.textContent=Object.hasOwn(d.users,n.dataset.user)?d.users[n.dataset.user]:"—"});document.querySelectorAll("[data-ktalk-user]").forEach(n=>{n.textContent=d.ktalk_users&&Object.hasOwn(d.ktalk_users,n.dataset.ktalkUser)?d.ktalk_users[n.dataset.ktalkUser]:"—"});document.querySelectorAll("[data-transport]").forEach(n=>{const v=d.transports?.[n.dataset.transport]||d.transport_default||"Нет свежих данных";n.textContent=v;n.className=v.startsWith("Онлайн")?"good session-on":"muted"});document.querySelectorAll("[data-history-bar]").forEach(n=>{const w=h.widths[Number(n.dataset.historyBar)];if(Number.isFinite(w))n.style.width=Math.max(0,Math.min(100,w))+"%"});document.querySelectorAll("[data-ktalk-history-bar]").forEach(n=>{const w=h.ktalk_widths?.[Number(n.dataset.ktalkHistoryBar)];if(Number.isFinite(w))n.style.width=Math.max(0,Math.min(100,w))+"%"});document.querySelectorAll("[data-activity]").forEach(n=>{const v=d.available?h.activity[n.dataset.activity]:null;n.textContent=v?(v==="Недавний трафик"||v==="Нет недавнего трафика"?v+" МТС":v):"Нет данных";n.className=v==="Недавний трафик"?"good session-on":"muted"});if(!d.available){document.querySelectorAll("[data-live=recent_count]").forEach(n=>n.textContent="—")}status.textContent=d.available||d.ktalk_available?"":"Статистика временно недоступна";}catch(e){status.textContent="Нет связи · предыдущие данные";document.querySelectorAll("[data-transport],[data-live=state],[data-live=ktalk_state],[data-live=ktalk_sync],[data-live=ktalk_sync_short]").forEach(n=>{n.textContent="Нет свежих данных";n.className="muted"});document.querySelectorAll("[data-activity]").forEach(n=>{n.textContent="Нет данных";n.className="muted"});document.querySelectorAll("[data-live=recent_count]").forEach(n=>n.textContent="—");document.querySelectorAll("[data-live=state]").forEach(n=>{n.textContent="Нет свежих данных";n.className="warn"})}finally{clearTimeout(timeout);liveBusy=false;if(!document.hidden){clearTimeout(liveTimer);liveTimer=setTimeout(()=>{liveTimer=null;refreshLive()},REFRESH_MS)}}}function requestFresh(minAge){if(document.hidden||liveBusy)return;const age=lastAttempt===null?Infinity:Math.max(0,Date.now()-lastAttempt);if(age>=minAge){refreshLive();return}if(liveTimer===null)liveTimer=setTimeout(()=>{liveTimer=null;refreshLive()},Math.max(0,REFRESH_MS-age))}function visibility(){clearTimeout(liveTimer);liveTimer=null;if(!document.hidden)requestFresh(REFRESH_MS)}document.addEventListener("visibilitychange",visibility);window.addEventListener("beforeinstallprompt",e=>e.preventDefault());const screenNames=["home","access","traffic","system"];let currentScreen=null;function navState(){const name=screenNames.includes(location.hash.slice(1))?location.hash.slice(1):"home";document.querySelectorAll("main > div[data-screen]").forEach(n=>n.hidden=n.dataset.screen!==name);document.querySelectorAll("nav a").forEach(a=>{if(a.hash==="#"+name)a.setAttribute("aria-current","location");else a.removeAttribute("aria-current")});document.documentElement.dataset.activeScreen=name;if(currentScreen!==name){currentScreen=name;window.scrollTo({top:0,left:0,behavior:"instant"})}requestFresh(NAV_REFRESH_MS)}document.querySelectorAll("nav a").forEach(a=>a.addEventListener("click",e=>{if(e.defaultPrevented||e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();if(location.hash!==a.hash){try{history.pushState(null,"",a.hash)}catch(err){location.hash=a.hash}}navState()}));window.addEventListener("hashchange",navState);window.addEventListener("popstate",navState);window.addEventListener("pageshow",e=>{if(e.persisted)navState()});navState();/* NAV_REFRESH_END *//* THEME_CONTROLLER_START */const themeMedia=window.matchMedia("(prefers-color-scheme: dark)");const themeKey="obhodus-manager-theme";const themeChoices=["system","light","dark"];let themeChoice="system";try{const saved=localStorage.getItem(themeKey);if(themeChoices.includes(saved))themeChoice=saved}catch(e){}function applyTheme(){const dark=themeChoice==="dark"||(themeChoice==="system"&&themeMedia.matches);document.documentElement.dataset.theme=dark?"dark":"light";document.querySelector("meta[name=theme-color]").content=dark?"#1a191c":"#f3f2f5";document.querySelectorAll("[data-theme-choice]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.themeChoice===themeChoice)));const toggle=document.getElementById("theme-toggle");toggle.setAttribute("aria-label",dark?"Включить светлую тему":"Включить тёмную тему");toggle.title=dark?"Светлая тема":"Тёмная тема";toggle.innerHTML=dark?\'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19m0-14-1.5 1.5m-11 11L5 19"/></svg>\':\'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" aria-hidden="true"><path d="M20 15.5A8.8 8.8 0 0 1 8.5 4 9 9 0 1 0 20 15.5Z"/></svg>\'}function selectTheme(choice){if(!themeChoices.includes(choice))return;themeChoice=choice;try{localStorage.setItem(themeKey,choice)}catch(e){}applyTheme()}document.querySelectorAll("[data-theme-choice]").forEach(b=>b.addEventListener("click",()=>selectTheme(b.dataset.themeChoice)));document.getElementById("theme-toggle").addEventListener("click",()=>selectTheme(document.documentElement.dataset.theme==="dark"?"light":"dark"));if(themeMedia.addEventListener)themeMedia.addEventListener("change",()=>{if(themeChoice==="system")applyTheme()});else if(themeMedia.addListener)themeMedia.addListener(()=>{if(themeChoice==="system")applyTheme()});applyTheme();/* THEME_CONTROLLER_END */</script></html>'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send(self,status,body='',headers=(),nonce='',content_type='text/html; charset=utf-8'):
        raw=body if isinstance(body,bytes) else body.encode(); self.send_response(status)
        for k,v in [('Content-Type',content_type),('Cache-Control','no-store'),('Referrer-Policy','no-referrer'),('X-Content-Type-Options','nosniff'),('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self'; manifest-src 'self'; script-src 'nonce-"+nonce+"'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"),('Content-Length',str(len(raw))),*headers]: self.send_header(k,v)
        self.end_headers(); self.wfile.write(raw)
    def auth(self):
        if self.headers.get('Host') not in ('127.0.0.1:8790','localhost:8790'): self.send(403,'Forbidden');return False
        if not hmac.compare_digest(self.headers.get('Authorization','').encode(),b'Basic '+base64.b64encode(('admin:'+self.server.password).encode())):
            self.send(401,'Login required',[('WWW-Authenticate','Basic realm="Obhodus Manager"')]);return False
        if self.path.split('?',1)[0]!='/': self.send(404,'Not found');return False
        return True
    def render(self,status,message=''):
        nonce=secrets.token_urlsafe(24)
        with LOCK: self.send(status,page(self.server.csrf,message,nonce),nonce=nonce)
    def do_GET(self):
        if not self.auth(): return
        if self.path=='/?view=manifest':
            self.send(200,json.dumps(app_manifest(),ensure_ascii=False),content_type='application/manifest+json')
        elif self.path in ('/?view=icon192','/?view=icon512'):
            self.send(200,app_icon(int(self.path[-3:])),content_type='image/png')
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
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=4096 or self.headers.get_content_type()!='application/x-www-form-urlencoded': raise ValueError('Invalid request')
            fields=parse_qs(self.rfile.read(n).decode(),strict_parsing=True,max_num_fields=6)
            if any(len(v)!=1 for v in fields.values()) or not hmac.compare_digest(fields.get('csrf',[''])[0],self.server.csrf): self.send(403,'Forbidden');return
            action=fields.get('action',[''])[0]
            if action=='copy_bundle':
                if self.headers.get('Accept')!='application/json': raise ValueError('Invalid request')
                uri=copy_bundle(fields.get('id',[''])[0])
                self.send(200,json.dumps({'uri':uri},ensure_ascii=False),content_type='application/json; charset=utf-8'); return
            if action in ('create_mts','create_ktalk','create_bundle'):
                uri=create_for_carrier({'create_mts':'mtslink','create_ktalk':'ktalk','create_bundle':'bundle'}[action],fields.get('id',[''])[0],fields.get('name',[''])[0])
                if self.headers.get('Accept')=='application/json':
                    self.send(200,json.dumps({'uri':uri},ensure_ascii=False),content_type='application/json; charset=utf-8'); return
            elif action=='check_updates':
                with LOCK: check_updates()
            elif action=='set_budget':
                with LOCK: set_budget(fields.get('name',[''])[0])
            elif action=='renew_billing':
                renew_billing(fields.get('id',[''])[0])
            else: mutate(action,fields.get('id',[''])[0],fields.get('name',[''])[0])
            self.send(303,headers=[('Location','/#traffic' if action=='set_budget' else '/#system' if action in ('check_updates','renew_billing') else '/#access')])
        except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
            if self.headers.get('Accept')=='application/json':
                self.send(400,json.dumps({'error':'Создание не подтверждено. Проверьте синхронизацию и список пользователей.'},ensure_ascii=False),content_type='application/json; charset=utf-8'); return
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
    modes={'install':install,'serve':serve,'diagnose':lambda:print(json.dumps(diagnostic(),indent=2)),'attach':attach,'check-updates':lambda: print(json.dumps(check_updates()))}
    if len(sys.argv)!=2 or sys.argv[1] not in modes: raise SystemExit('Usage: manager.py install|serve|diagnose|attach|check-updates')
    modes[sys.argv[1]]()
