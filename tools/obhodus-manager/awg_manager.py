"""Private, local administration of an existing AmneziaWG 2/3 container.
No server installation, daemon restart, automatic protocol upgrade or secrets in diagnostics.
"""
import stat,base64, hashlib, html, importlib.util, io, ipaddress, json, os, re, secrets, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from contextlib import contextmanager
from urllib.request import Request,urlopen
import fcntl

CONTAINER='amnezia-awg2'
IFACE='awg0'
CONFIG='/opt/amnezia/awg/awg0.conf'
MAX_CONFIG=2*1024*1024
KEY=re.compile(r'[A-Za-z0-9+/]{43}=\Z')
ID=re.compile(r'[0-9a-f]{32}\Z')
CANONICAL={k.lower():k for k in ('Jc','Jmin','Jmax','S1','S2','S3','S4','H1','H2','H3','H4','I1','I2','I3','I4','I5','HeaderProtectionKey','ContentPaddingAddition','RekeyAfterTime','RekeyTimeout','RejectAfterTime','KeepaliveTimeout','MaxHandshakeAttempts','RandomTrailers','DisableCookies','DNS','MTU')}
PARAMS=set(CANONICAL)-{'dns','mtu'}
CLIENT={'address','dns','mtu','privatekey','listenport',*PARAMS}
PEER={'publickey','presharedkey','allowedips','endpoint','persistentkeepalive','advancedsecurity'}
LIMIT=1500
# Vendored pinned qrcode and PyPNG (no network, no system package changes).
VENDOR=Path(__file__).resolve().parent/'vendor'
if VENDOR.is_dir(): sys.path.insert(0,str(VENDOR))
class AwgError(ValueError): pass
def fail(message): raise AwgError(message)
def key(s):
    if not isinstance(s,str) or not KEY.fullmatch(s): fail('Некорректный ключ AWG.')
    try: b=base64.b64decode(s,validate=True)
    except ValueError: fail('Некорректный ключ AWG.')
    if len(b)!=32 or not any(b) or base64.b64encode(b).decode()!=s: fail('Некорректный ключ AWG.')
    return s
def section_config(raw):
    if not isinstance(raw,str) or len(raw)>MAX_CONFIG or '\x00' in raw: fail('Некорректный формат конфигурации.')
    sections=[]
    for line in raw.splitlines():
        content=line.split('#',1)[0].strip()
        if not content: continue
        if content.startswith('['):
            if content not in ('[Interface]','[Peer]'): fail('Неизвестный раздел конфигурации.')
            sections.append((content[1:-1],{}))
        else:
            if not sections or '=' not in content: fail('Некорректный формат конфигурации.')
            k,v=(x.strip() for x in content.split('=',1)); lower=k.lower()
            if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]*',k) or (lower in sections[-1][1] and lower not in ('preup','postup','predown','postdown')) or not v: fail('Некорректное поле конфигурации.')
            sections[-1][1][lower]=v
    if not sections or sections[0][0]!='Interface' or any(n!='Peer' for n,_ in sections[1:]): fail('Нужны Interface и Peer.')
    return sections[0][1],[d for n,d in sections[1:]]
def norm_ips(value):
    try: return tuple(sorted(str(ipaddress.ip_network(v.strip(),strict=False)) for v in value.split(',')))
    except ValueError: fail('Некорректные AllowedIPs.')
def file_peers(peers):
    result={}
    for p in peers:
        pub=key(p.get('publickey'))
        if pub in result: fail('Повторяющийся серверный peer.')
        result[pub]=norm_ips(p.get('allowedips',''))
    return result
def parse_live(raw):
    result={}
    for line in raw.splitlines():
        parts=line.split(maxsplit=1)
        if len(parts)!=2: fail('Не удалось прочитать список подключений.')
        pub=key(parts[0])
        if pub in result: fail('Повторяющийся серверный peer.')
        result[pub]=norm_ips(','.join(re.split(r'[,\s]+',parts[1].strip()))) if parts[1]!='(none)' else ()
    return result
def allocate(interface, peers):
    try: nets=[ipaddress.ip_interface(x.strip()) for x in interface['address'].split(',')]
    except (ValueError,KeyError): fail('Неизвестная адресная сеть сервера.')
    ipv4=[x for x in nets if x.version==4]
    if len(ipv4)!=1 or ipv4[0].network.num_addresses>65536: fail('Неподдерживаемая адресная сеть.')
    own=ipv4[0]; used=[ipaddress.ip_network(x) for v in peers.values() for x in v if ':' not in x]
    for addr in own.network.hosts():
        if addr!=own.ip and not any(addr in x for x in used): return str(addr)+'/32'
    fail('Свободных адресов нет.')
def endpoint(value):
    if not re.fullmatch(r'(?:[a-zA-Z0-9.-]{1,253}|\[[0-9a-fA-F:]+\]):[0-9]{1,5}',value): fail('Некорректный адрес сервера.')
    if not 1<=int(value.rsplit(':',1)[1])<=65535: fail('Некорректный порт.')
    return value
def atomic(path,data):
    fd,tmp=tempfile.mkstemp(prefix='.awg-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            os.fchmod(f.fileno(),0o600); f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
        d=os.open(path.parent,os.O_DIRECTORY)
        try: os.fsync(d)
        finally: os.close(d)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def run(*args, data=None, timeout=12):
    try:
        r=subprocess.run(('docker','exec','-i',CONTAINER,*args),input=data,capture_output=True,text=True,timeout=timeout,check=False)
    except (OSError,subprocess.SubprocessError): fail('AmneziaWG недоступна на сервере.')
    if r.returncode or len(r.stdout)>MAX_CONFIG: fail('AmneziaWG не подтвердила операцию.')
    return r.stdout
def read_server(call=run):
    raw=call('cat',CONFIG)
    iface,peers=section_config(raw)
    live=parse_live(call('awg','show',IFACE,'allowed-ips'))
    if live!=file_peers(peers): fail('Список действующих ключей не совпадает с файлом сервера. Изменения заблокированы.')
    pub=key(call('awg','show',IFACE,'public-key').strip())
    if key(call('awg','pubkey',data=key(iface['privatekey'])+'\n').strip())!=pub: fail('Ключ интерфейса не совпадает с сервером.')
    port=call('awg','show',IFACE,'listen-port').strip()
    if not port.isdecimal() or not 1<=int(port)<=65535: fail('Не удалось проверить порт.')
    return raw,iface,live,pub,port
# Fixed shell command, only a SHA (not configuration or secret) passed as argument.
# Candidate is sent on stdin. The original interface is retained, no systemctl/docker restart.
APPLY=r'''
set -eu
p=/opt/amnezia/awg/awg0.conf
[ -f "$p" ] && [ ! -L "$p" ]
umask 077
d=/opt/amnezia/awg/.obhodus-manager-lock
mkdir "$d"
# Keep the journal on ambiguous failure. Only clear following proven rollback or commit.
sha256sum "$p" | grep -q "^$1 " || { rmdir "$d"; exit 1; }
cp -p "$p" "$d/original.conf"
cat > "$d/awg0.conf"
chmod 600 "$d/awg0.conf"
# Validate syntax without changing the live interface.
awg-quick strip "$d/awg0.conf" > "$d/new.strip" || { rm -rf "$d"; exit 1; }
sha256sum "$p" | grep -q "^$1 " || { rm -rf "$d"; exit 1; }
printf '%s\n' "$2" "$3" "$4" > "$d/intent"
# Parse only the exact identified peer. The PSK never appears in argv or output.
extract_psk() {
  awk -v target="$2" '
   /^\[Peer\][[:space:]]*$/ { if (pub==target) {print psk; done=1; exit}; pub=""; psk="" }
   /^[[:space:]]*PublicKey[[:space:]]*=/ { sub(/^[^=]*=[[:space:]]*/,""); sub(/[[:space:]]*#.*/,""); sub(/[[:space:]]+$/,""); pub=$0 }
   /^[[:space:]]*PresharedKey[[:space:]]*=/ { sub(/^[^=]*=[[:space:]]*/,""); sub(/[[:space:]]*#.*/,""); sub(/[[:space:]]+$/,""); psk=$0 }
   END {if(!done && pub==target)print psk}
  ' "$1"
}
set_peer() {
  extract_psk "$1" "$2" > "$d/psk"
  # Add security flag only when the reviewed source server peer had it.
  src="$1"; pub="$2"; ip="$3"; mode="$4"
  set -- awg set awg0 peer "$pub" allowed-ips "$ip"
  if grep -q '[^[:space:]]' "$d/psk"; then set -- "$@" preshared-key "$d/psk"; fi
  if [ "$mode" != absent ]; then set -- "$@" advanced-security "$mode"; fi
  "$@" 
}
has_peer() { awg show awg0 peers | grep -Fxq "$1"; }
has_address() { awg show awg0 allowed-ips | awk -v pub="$1" -v ip="$2" '$1==pub && $2==ip && NF==2 {ok=1} END{exit !ok}'; }
if [ "$4" = add ]; then
  ! has_peer "$2" || exit 1
  if ! set_peer "$d/awg0.conf" "$2" "$3" "$5" || ! has_address "$2" "$3"; then
    awg set awg0 peer "$2" remove && ! has_peer "$2" && rm -rf "$d"
    exit 1
  fi
else
  has_address "$2" "$3" || exit 1
  if ! awg set awg0 peer "$2" remove || has_peer "$2"; then
    set_peer "$d/original.conf" "$2" "$3" "$5" && has_address "$2" "$3" && rm -rf "$d"
    exit 1
  fi
fi
if ! sha256sum "$p" | grep -q "^$1 " || ! mv -f "$d/awg0.conf" "$p"; then
  if [ "$4" = add ]; then
    awg set awg0 peer "$2" remove && ! has_peer "$2" && rm -rf "$d"
  else
    set_peer "$d/original.conf" "$2" "$3" "$5" && has_address "$2" "$3" && rm -rf "$d"
  fi
  exit 1
fi
sync "$p" 2>/dev/null || sync
rm -rf "$d"
'''
def apply(raw,new,pub,addr,action,advanced='absent',call=run):
    key(pub)
    if ipaddress.ip_network(addr).prefixlen!=32 or action not in ('add','remove') or advanced not in ('absent','true','false'): fail('Некорректная операция.')
    expected=file_peers(section_config(new)[1])
    call('sh','-c',APPLY,'sh',hashlib.sha256(raw.encode()).hexdigest(),pub,addr,action,advanced,data=new)
    after,_,live,_,_=read_server(call)
    if after!=new or live!=expected: fail('Файл сервера изменился; проверьте состояние.')
    return live
def remove_peer(raw,pub):
    # Preserve the exact bytes of all unrelated sections, including comments.
    blocks=re.split(r'(?m)(?=^[ \t]*\[Peer\][ \t]*$)',raw)
    hits=[]
    for ix,b in enumerate(blocks[1:],1):
        m=re.search(r'(?im)^\s*PublicKey\s*=\s*([^#\s]+)',b)
        if m and m[1]==pub: hits.append(ix)
    if len(hits)!=1: fail('Не найден единственный управляемый ключ.')
    return ''.join(b for i,b in enumerate(blocks) if i!=hits[0])
def parse_transfer(raw):
    """The server's kernel counters, not a history or a session clock."""
    result={}
    for line in raw.splitlines():
        parts=line.split()
        if len(parts)!=3: fail('Некорректные счётчики трафика.')
        pub=key(parts[0])
        if pub in result or any(not re.fullmatch(r'[0-9]{1,20}',v) or int(v)>2**64-1 for v in parts[1:]): fail('Некорректные счётчики трафика.')
        # AWG reports RX/TX from the server perspective. UI uses client direction.
        result[pub]={'upload':int(parts[1]),'download':int(parts[2])}
    return result

def expected_peer(v,pub):
    """Restore only the exact managed peer from its existing private config."""
    iface,peers=section_config(v['config'])
    if len(peers)!=1 or key(peers[0].get('publickey'))!=pub or norm_ips(iface.get('address',''))!=(v['address'],): fail('Сохранённый ключ относится к другому серверу.')
    source=peers[0];mode=v.get('advanced','absent')
    if mode not in ('absent','true','false'): fail('Неизвестный режим защиты.')
    row={'publickey':key(v['public']),'allowedips':v['address']}
    if source.get('presharedkey'): row['presharedkey']=key(source['presharedkey'])
    if mode!='absent': row['advancedsecurity']=mode
    return row

def exact_managed(raw,v,live,pub,server_rows=None):
    expected=expected_peer(v,pub)
    if v['public'] not in live: return False
    if server_rows is None: server_rows={r['publickey']:r for r in section_config(raw)[1]}
    if server_rows.get(v['public'])!=expected or live[v['public']]!=(v['address'],): fail('Настройки пользователя изменены вне панели.')
    return True

def access_state(v,present):
    op=v.get('access_op')
    if op=='block': return 'retry_block' if present else 'blocked'
    if op=='unblock': return 'active' if present else 'retry_unblock'
    if op is not None: return 'conflict'
    if v.get('blocked'): return 'conflict' if present else 'blocked'
    return 'active' if present else 'unconfirmed'

def bounded_lock(fd,seconds=6):
    end=time.monotonic()+seconds
    while True:
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if time.monotonic()>=end:fail('Панель занята другой операцией. Повторите проверку позже.')
            time.sleep(.05)

def fingerprint(public):
    return hashlib.sha256(key(public).encode('ascii')).hexdigest()

class Manager:
    def __init__(self,state,call=run):
        self.state=Path(state); self.call=call
    @contextmanager
    def lock(self,mutate=False,wait_seconds=None):
        path=self.state/'awg-manager'
        path.mkdir(mode=0o700,exist_ok=True)
        if path.is_symlink() or path.stat().st_mode&0o077: fail('Небезопасное хранилище.')
        def open_lock(name):
            fd=os.open(path/name,os.O_APPEND|os.O_CREAT|os.O_WRONLY|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                os.close(fd);fail('Небезопасный файл блокировки.')
            return os.fdopen(fd,'a')
        if not mutate:
            with open_lock('lock') as f:
                bounded_lock(f); yield path
            return
        # A deployment may briefly expose the new read-only UI for health
        # checks while automatic rollback is still possible. Refuse mutations.
        with open_lock('upgrade.lock') as upgrade:
            try: fcntl.flock(upgrade,fcntl.LOCK_SH|fcntl.LOCK_NB)
            except BlockingIOError: fail('Обновление панели. Повторите после завершения.')
            with open_lock('lock') as f:
                bounded_lock(f,6 if wait_seconds is None else wait_seconds)
                yield path
    def load(self,p):
        try:fd=os.open(p/'clients.json',os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        except FileNotFoundError:return {'template':None,'clients':{}}
        with os.fdopen(fd,'rb') as f:
            info=os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_mode&0o077 or info.st_size>48*1024*1024:
                fail('Небезопасное хранилище AmneziaWG.')
            doc=json.load(f)
        if not isinstance(doc,dict) or set(doc)!={'template','clients'} or not isinstance(doc['clients'],dict) or not (doc['template'] is None or isinstance(doc['template'],dict)):fail('Хранилище AmneziaWG повреждено.')
        seen=set()
        for uid,v in doc['clients'].items():
            if not ID.fullmatch(uid) or not isinstance(v,dict) or not isinstance(v.get('name'),str) or not isinstance(v.get('public'),str) or v['public'] in seen:
                fail('Неоднозначный профиль Wi-Fi.')
            seen.add(key(v['public']))
        return doc
    def save(self,p,doc): atomic(p/'clients.json',json.dumps(doc,ensure_ascii=False))
    def probe(self,bindings=None):
        with self.lock() as p:
            doc=self.load(p); raw,iface,live,pub,port=read_server(self.call)
            managed={v['public']:v for v in doc['clients'].values()}
            rows=[]
            handshake={}
            try:
                for line in self.call('awg','show',IFACE,'latest-handshakes').splitlines():
                    k,v=line.split(); handshake[key(k)]=int(v)
            except (AwgError,ValueError): pass
            version='Не определена'
            try:
                v=self.call('awg','--version').strip()
                match=re.search(r'v\d+\.\d+\.\d+(?:-\d+)?',v)
                if match: version=match[0]
            except AwgError: pass
            # Build metadata under the existing lock, but do not perform transfer I/O here.
            traffic_rows={}
            existing_rows={r['publickey']:r for r in section_config(raw)[1]}
            # Never attribute counters for unknown/removed peers or infer zero from failure.
            source=(doc['template'] or {}).get('source_public')
            for uid,v in doc['clients'].items():
                try: present=exact_managed(raw,v,live,pub,existing_rows); status=access_state(v,present)
                except (AwgError,ValueError,TypeError,KeyError): status='conflict';present=False
                if bindings:
                    bound=bindings.get(uid,{})
                    if (bound.get('wifi') and bound['wifi']!=hashlib.sha256(v['public'].encode()).hexdigest()) or (bound.get('server') and bound['server']!=hashlib.sha256(pub.encode()).hexdigest()):
                        status='conflict';present=False
                protected=v['public']==source
                rows.append({'id':uid,'name':v['name'],'address':v['address'],'active':status=='active','status':status,'protected':protected,'pending':v.get('pending',False),'handshake':handshake.get(v['public'],0) if present else 0,'traffic':None})
                if present: traffic_rows[v['public']]=rows[-1]
            prior=[]
            source=(doc['template'] or {}).get('source_public')
            tracked={v.get('wifi') for v in (bindings or {}).values()}
            for k in sorted(set(live)-set(managed)):
                fingerprint=hashlib.sha256(k.encode()).hexdigest()
                row=existing_rows[k]
                can_revoke=fingerprint not in tracked and k!=source and bool(source) and len(live[k])==1 and live[k][0].endswith('/32') and set(row)<={'publickey','allowedips','presharedkey','advancedsecurity'}
                prior.append({'id':fingerprint,'fingerprint':fingerprint[:10],'address':', '.join(live[k]),'handshake':handshake.get(k,0),'can_revoke':can_revoke,'traffic':None})
                traffic_rows[k]=prior[-1]
            locked=False
            try: self.call('test','!','-d','/opt/amnezia/awg/.obhodus-manager-lock')
            except AwgError: locked=True
            result={'ready':True,'template':bool(doc['template'] and doc['template']['server']==pub),'peers':len(live),'external':len(prior),'prior':prior,'rows':rows,'version':version,'port':port,'qr':bool(importlib.util.find_spec('qrcode') and importlib.util.find_spec('png')),'locked':locked}
            statefile=p/'clients.json'
            def stamp():
                try:
                    st=statefile.stat(); return (st.st_ino,st.st_mtime_ns,st.st_size)
                except FileNotFoundError: return None
            snapshot=stamp()
        # Read-only counters OUTSIDE the mutation lock, once per explicit status load.
        # Atomic state replacement detects an intervening block/re-add and drops
        # potentially stale readings instead of misattributing a peer epoch.
        if traffic_rows:
            try:
                counters=run('awg','show',IFACE,'transfer',timeout=2) if self.call is run else self.call('awg','show',IFACE,'transfer')
                transfer=parse_transfer(counters)
                if stamp()==snapshot:
                    for public,row in traffic_rows.items(): row['traffic']=transfer.get(public)
            except (AwgError,ValueError,OSError): pass
        return result
    def updates(self):
        # Read-only: only compare actual tools version with official stable release.
        installed=self.call('awg','--version').strip()
        match=re.search(r'v(\d+\.\d+\.\d+)',installed)
        try:
            req=Request('https://api.github.com/repos/amnezia-vpn/amneziawg-tools/releases/latest',headers={'User-Agent':'Obhodus-Manager/1.3.26','Accept':'application/vnd.github+json'})
            with urlopen(req,timeout=6) as response:
                raw=response.read(1024*1024+1)
            if len(raw)>1024*1024: fail('Ответ GitHub слишком большой.')
            d=json.loads(raw)
            tag=d.get('tag_name','')
            if d.get('draft') or d.get('prerelease') or not re.fullmatch(r'v\d+\.\d+\.\d+',tag): fail('Версия инструментов не подтверждена.')
            # Date/build tag ordering only; engine and client releases remain independent.
            if not match: state='Сравнение недоступно'
            else:
                current=tuple(map(int,match[1].split('.'))); latest=tuple(map(int,tag[1:].split('.')))
                state='Есть обновление инструментов' if latest>current else ('Инструменты актуальны' if latest==current else 'Установленная версия новее')
            return {'status':state,'latest':tag}
        except (OSError,ValueError,TypeError,KeyError): fail('Не удалось проверить официальные обновления.')
    def template(self,raw,request_id=None):
        # The owner supplies a known working client config once, on the private panel.
        # Neither the source private key nor preshared key is retained.
        if not isinstance(raw,str) or not raw.strip():fail('Выберите файл .conf или вставьте его текст.')
        if len(raw.encode('utf-8'))>20000: fail('Конфигурация слишком большая.')
        if request_id is not None and (not isinstance(request_id,str) or not ID.fullmatch(request_id)):fail('Неверный идентификатор проверки.')
        raw=raw.lstrip('\ufeff') # UTF-8 BOM from exported Windows/Android files
        iface,peers=section_config(raw)
        if len(peers)!=1 or not set(iface)<=CLIENT or not set(peers[0])<=PEER: fail('Неподдерживаемая конфигурация клиента.')
        peer=peers[0]
        with self.lock(mutate=True,wait_seconds=4) as p:
            # Template validation reads only local AWG state; bounded separately
            # from existing create/revoke transaction calls.
            deadline=time.monotonic()+16
            def call(*args,data=None):
                remaining=deadline-time.monotonic()
                if remaining<=0:fail('Проверка сервера заняла слишком много времени. Повторите.')
                if self.call is run:return run(*args,data=data,timeout=min(4,remaining))
                return self.call(*args,data=data)
            call('test','!','-d','/opt/amnezia/awg/.obhodus-manager-lock')
            server,meta,live,pub,port=read_server(call)
            if key(peer.get('publickey'))!=pub: fail('Конфигурация не относится к этому серверу.')
            existing=key(call('awg','pubkey',data=key(iface.get('privatekey'))+'\n').strip())
            if existing not in live: fail('Не найден действующий клиент этого сервера.')
            if not norm_ips(peer.get('allowedips','')): fail('Маршруты не заданы.')
            address=norm_ips(iface.get('address',''))
            if len(address)!=1 or live[existing]!=address or ':' in address[0]: fail('Неподдерживаемый адрес клиента.')
            server_peer=next((v for v in section_config(server)[1] if v.get('publickey')==existing),None)
            if not server_peer or peer.get('presharedkey','')!=server_peer.get('presharedkey',''): fail('PSK исходной конфигурации не совпадает с сервером.')
            modes=[server_peer.get('advancedsecurity','absent').lower(),peer.get('advancedsecurity','absent').lower()]
            if any(v not in ('true','false','absent') for v in modes): fail('Неподдерживаемый режим защиты.')
            if any(k in server_peer for k in ('endpoint','persistentkeepalive')): fail('Исходный peer использует нестандартные серверные настройки.')
            # Ensure obfuscation settings are present; retain only the supplied working client's options.
            if not any(k in PARAMS for k in iface): fail('В конфигурации не найдено параметров AmneziaWG.')
            # For existing 3.1 installations, preserve keepalive range and header protection.
            options={k:v for k,v in iface.items() if k not in ('privatekey','address','listenport')}
            doc=self.load(p); candidate={'server':pub,'source_public':existing,'options':options,'endpoint':endpoint(peer['endpoint']),'allowedips':peer['allowedips'],'keepalive':peer.get('persistentkeepalive','25'),'psk':bool(peer.get('presharedkey')),'server_advanced':modes[0],'client_advanced':modes[1]}
            if request_id is not None:candidate['revision']=request_id
            if doc['template'] and request_id is not None and doc['template'].get('revision')==request_id:
                if doc['template']!=candidate:fail('Запрос уже использован для другой конфигурации.')
                return
            doc['template']=candidate;self.save(p,doc)
    def seed_template(self,seed):
        """Root-only local provisioning, with no imported client private key or PSK."""
        fields={'server','source_public','address','psk_sha256','hpk_sha256','options','endpoint','allowedips','keepalive','client_advanced'}
        if not isinstance(seed,dict) or set(seed)!=fields: fail('Неверные данные настройки профиля.')
        server=key(seed['server']); source=key(seed['source_public'])
        address=seed['address']
        try:
            if not isinstance(address,str) or ipaddress.ip_network(address,strict=True).version!=4 or not address.endswith('/32'): raise ValueError()
        except ValueError: fail('Нужен IPv4-адрес действующего клиента /32.')
        for name in ('psk_sha256','hpk_sha256'):
            value=seed[name]
            if value is not None and (not isinstance(value,str) or not re.fullmatch(r'[0-9a-f]{64}',value)):fail('Неверное подтверждение настроек профиля.')
        options=seed['options']
        if not isinstance(options,dict) or not set(options)<=set(CANONICAL)-{'headerprotectionkey'}: fail('Неподдерживаемые параметры клиента.')
        def field(value):
            if not isinstance(value,str) or not value or len(value)>2048 or any(ord(c)<32 or ord(c)==127 or c=='#' for c in value) or value!=value.strip():fail('Некорректный параметр клиента.')
            return value
        options={k:field(v) for k,v in options.items()}
        def checked_range(value,maximum,allow_range=True):
            if not re.fullmatch(r'[0-9]+(?:-[0-9]+)?' if allow_range else r'[0-9]+',value):fail('Некорректный диапазон AmneziaWG.')
            parts=[int(v) for v in value.split('-')]
            if any(v>maximum for v in parts) or parts[0]>parts[-1]:fail('Некорректный диапазон AmneziaWG.')
        for name,value in options.items():
            if name in ('jc','jmin','jmax','s1','s2','s3','s4'):checked_range(value,65535,False)
            elif name in ('h1','h2','h3','h4'):checked_range(value,2**32-1)
            elif name in ('contentpaddingaddition','rekeyaftertime','rekeytimeout','rejectaftertime','keepalivetimeout','maxhandshakeattempts'):checked_range(value,65535)
            elif name in ('randomtrailers','disablecookies') and value.lower() not in ('on','off','0','1'):fail('Некорректный флаг AmneziaWG.')
            elif name=='mtu':checked_range(value,65535,False)
        allowed=field(seed['allowedips']); norm_ips(allowed)
        target=endpoint(field(seed['endpoint']))
        keepalive=field(seed['keepalive'])
        checked_range(keepalive,65535)
        mode=seed['client_advanced']
        if mode not in ('absent','true','false'):fail('Неподдерживаемый режим защиты.')
        if not any(k in PARAMS for k in options) and seed['hpk_sha256'] is None:fail('Нет настроек AmneziaWG.')
        with self.lock(mutate=True,wait_seconds=4) as p:
            deadline=time.monotonic()+16
            def call(*args,data=None):
                remaining=deadline-time.monotonic()
                if remaining<=0:fail('Проверка сервера заняла слишком много времени.')
                if self.call is run:return run(*args,data=data,timeout=min(4,remaining))
                return self.call(*args,data=data)
            call('test','!','-d','/opt/amnezia/awg/.obhodus-manager-lock')
            raw,iface,live,pub,port=read_server(call)
            if server!=pub:fail('Рабочий профиль относится к другому интерфейсу или серверу.')
            if source not in live:fail('Исходный клиент не найден среди действующих ключей сервера.')
            if live[source]!=(address,):fail('Адрес исходного клиента не совпадает с AllowedIPs сервера.')
            row=next((v for v in section_config(raw)[1] if v.get('publickey')==source),None)
            if row is None:fail('Исходный клиент отсутствует в конфигурации сервера.')
            if set(row)-{'publickey','allowedips','presharedkey','advancedsecurity'}:fail('Исходный клиент использует нестандартные серверные настройки.')
            def match_digest(value,digest,label):
                actual=hashlib.sha256(key(value).encode('utf-8')).hexdigest() if value else None
                if actual!=digest:fail(label+' исходного клиента не совпадает с сервером.')
            match_digest(row.get('presharedkey'),seed['psk_sha256'],'PSK')
            match_digest(iface.get('headerprotectionkey'),seed['hpk_sha256'],'Защита заголовков')
            if seed['hpk_sha256'] is not None:options['headerprotectionkey']=key(iface['headerprotectionkey'])
            server_mode=row.get('advancedsecurity','absent').lower()
            if server_mode not in ('absent','true','false'):fail('Неподдерживаемый режим защиты сервера.')
            candidate={'server':pub,'source_public':source,'options':options,'endpoint':target,'allowedips':allowed,'keepalive':keepalive,'psk':seed['psk_sha256'] is not None,'server_advanced':server_mode,'client_advanced':mode}
            doc=self.load(p)
            prior=doc['template']
            if prior:
                if {k:v for k,v in prior.items() if k!='revision'}==candidate:return False
                fail('Рабочий шаблон уже существует; автоматическая замена запрещена.')
            # All validation is read-only. Only the atomic Manager metadata is written.
            doc['template']=candidate;self.save(p,doc);return True
    def template_receipt(self,request_id):
        if not isinstance(request_id,str) or not ID.fullmatch(request_id):fail('Неверный идентификатор проверки.')
        p=self.state/'awg-manager'
        if not p.exists():return {'saved':False}
        if p.is_symlink() or p.stat().st_mode&0o077:fail('Небезопасное хранилище.')
        # Atomic file replacement means a concurrent read sees old or new complete metadata.
        # No Docker invocation and no mutation lock: a slow import cannot block receipt lookups.
        doc=self.load(p)
        return {'saved':bool(doc['template'] and doc['template'].get('revision')==request_id)}
    def has_client(self,uid):
        with self.lock() as p:return uid in self.load(p)['clients']
    def issue_preflight(self):
        with self.lock() as p:
            doc=self.load(p); _,_,live,pub,_=read_server(self.call)
            self.call('test','!','-d','/opt/amnezia/awg/.obhodus-manager-lock')
            if not doc['template'] or doc['template']['server']!=pub: fail('Сначала один раз подтвердите рабочий профиль Wi-Fi в разделе Пользователи.')
            if len(doc['clients'])>=LIMIT:fail('Достигнут лимит Wi-Fi подключений.')
    def resume_create(self,name,uid): return self.create(name,uid)
    def create(self,name,uid):
        if not isinstance(name,str) or not 1<=len(name.strip())<=80 or any(ord(x)<32 for x in name) or not ID.fullmatch(uid): fail('Укажите имя устройства.')
        with self.lock(mutate=True) as p:
            doc=self.load(p); raw,iface,live,pub,port=read_server(self.call)
            self.call('test','!','-d','/opt/amnezia/awg/.obhodus-manager-lock')
            if uid in doc['clients']:
                v=doc['clients'][uid]
                if v['name']!=name.strip(): fail('Идентификатор уже используется.')
                present=exact_managed(raw,v,live,pub)
                if v.get('pending') and not present and not v.get('blocked') and not v.get('access_op'):
                    # A failed/ambiguous first creation may have saved a private key
                    # but no live peer. Explicit retry reuses that exact key/address.
                    network=ipaddress.ip_network(v['address'])
                    if any(network.overlaps(ipaddress.ip_network(a)) for k,ips in live.items() if k!=v['public'] for a in ips if ':' not in a): fail('Адрес уже занят; выпуск остановлен.')
                    if any(other!=uid and row['address']==v['address'] for other,row in doc['clients'].items()): fail('Адрес зарезервирован другим пользователем.')
                    row=expected_peer(v,pub)
                    names={'publickey':'PublicKey','presharedkey':'PresharedKey','advancedsecurity':'AdvancedSecurity','allowedips':'AllowedIPs'}
                    extra='\n[Peer]\n'+''.join(names[k]+' = '+value+'\n' for k,value in row.items())
                    live=apply(raw,raw+('\n' if not raw.endswith('\n') else '')+extra,v['public'],v['address'],'add',v.get('advanced','absent'),self.call)
                config=self._confirmed(v,live)
                if v.get('pending'):v['pending']=False;self.save(p,doc)
                return config
            t=doc['template']
            if not t or t['server']!=pub: fail('Сначала импортируйте рабочую конфигурацию.')
            if len(doc['clients'])>=LIMIT: fail('Достигнут лимит подключений.')
            # Keep blocked/pending client addresses reserved across Manager/server restarts.
            reserved=dict(live)
            for saved in doc['clients'].values(): reserved.setdefault(saved['public'],(saved['address'],))
            addr=allocate(iface,reserved)
            private=key(self.call('awg','genkey').strip())
            public=key(self.call('awg','pubkey',data=private+'\n').strip())
            if public in reserved: fail('Повторяющийся ключ.')
            psk=key(self.call('awg','genpsk').strip()) if t['psk'] else ''
            client='[Interface]\nPrivateKey = '+private+'\nAddress = '+addr+'\n'
            client+=''.join(CANONICAL[k]+' = '+v+'\n' for k,v in t['options'].items())
            client+='\n[Peer]\nPublicKey = '+pub+'\n'+('PresharedKey = '+psk+'\n' if psk else '')+('AdvancedSecurity = '+t.get('client_advanced','absent')+'\n' if t.get('client_advanced','absent')!='absent' else '')+'AllowedIPs = '+t['allowedips']+'\nEndpoint = '+t['endpoint']+'\nPersistentKeepalive = '+t['keepalive']+'\n'
            extra='\n[Peer]\nPublicKey = '+public+'\n'+('PresharedKey = '+psk+'\n' if psk else '')+('AdvancedSecurity = '+t.get('server_advanced','absent')+'\n' if t.get('server_advanced','absent')!='absent' else '')+'AllowedIPs = '+addr+'\n'
            v={'name':name.strip(),'address':addr,'public':public,'config':client,'pending':True,'advanced':t.get('server_advanced','absent')}
            doc['clients'][uid]=v; self.save(p,doc)
            after=apply(raw,raw.rstrip()+'\n'+extra,public,addr,'add',v['advanced'],self.call)
            self._confirmed(v,after); v['pending']=False; self.save(p,doc); return client
    def _confirmed(self,v,live):
        if access_state(v,live.get(v['public'])==(v['address'],))!='active': fail('Ключ не подтверждён сервером или заблокирован.')
        return v['config']
    def export(self,uid):
        if not ID.fullmatch(uid): fail('Неверный идентификатор.')
        with self.lock() as p:
            doc=self.load(p); raw,_,live,pub,_=read_server(self.call)
            if uid not in doc['clients']: fail('Ключ не найден.')
            v=doc['clients'][uid]; exact_managed(raw,v,live,pub)
            return self._confirmed(v,live)
    def qr(self,uid):
        return qr_payload(self.export(uid))
    @staticmethod
    def make_qr(config):
        if len(config.encode())>2300:fail("Ключ слишком длинный для QR. Скопируйте текст.")
        try:
            import qrcode
            from qrcode.image.pure import PyPNGImage
            q=qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,box_size=5,border=4)
            q.add_data(config.encode('utf-8')); q.make(fit=True)
            out=io.BytesIO(); q.make_image(image_factory=PyPNGImage).save(out)
            data=out.getvalue()
        except (ImportError,ValueError,RuntimeError,OverflowError): fail('Не удалось создать QR-код.')
        if not data.startswith(b'\x89PNG\r\n\x1a\n') or len(data)>2*1024*1024: fail('Не удалось создать QR-код.')
        return data
    def revoke_existing(self,fingerprint):
        if not re.fullmatch(r'[0-9a-f]{64}',fingerprint): fail('Неверный идентификатор.')
        with self.lock(mutate=True) as p:
            doc=self.load(p); raw,_,live,pub,_=read_server(self.call)
            self.call('test','!','-d','/opt/amnezia/awg/.obhodus-manager-lock')
            t=doc['template']
            if not t or t['server']!=pub: fail('Сначала подтвердите рабочий профиль.')
            matches=[k for k in live if hashlib.sha256(k.encode()).hexdigest()==fingerprint]
            if len(matches)!=1: fail('Не найден единственный ключ.')
            target=matches[0]
            if target==t.get('source_public') or any(v['public']==target for v in doc['clients'].values()): fail('Подключение защищено от отзыва в этом разделе.')
            row=next(v for v in section_config(raw)[1] if v['publickey']==target)
            if set(row)-{'publickey','allowedips','presharedkey','advancedsecurity'} or len(live[target])!=1 or not live[target][0].endswith('/32'): fail('Для этого подключения нужен отдельный аудит.')
            addr=live[target][0]; mode=row.get('advancedsecurity','absent').lower()
            after=apply(raw,remove_peer(raw,target),target,addr,'remove',mode,self.call)
            if target in after: fail('Отзыв не подтверждён.')
    def _managed_target(self,doc,uid):
        v=doc['clients'].get(uid)
        if not v: fail('Ключ не найден.')
        if v['public']==(doc['template'] or {}).get('source_public'): fail('Исходное подключение защищено от изменений.')
        return v
    def set_access(self,uid,enabled):
        if not ID.fullmatch(uid) or type(enabled)!=bool: fail('Неверный идентификатор.')
        with self.lock(mutate=True) as p:
            doc=self.load(p); raw,_,live,pub,_=read_server(self.call)
            self.call('test','!','-d','/opt/amnezia/awg/.obhodus-manager-lock')
            v=self._managed_target(doc,uid); present=exact_managed(raw,v,live,pub); status=access_state(v,present)
            if status in ('conflict','unconfirmed'): fail('Состояние ключа не подтверждено; автоматические изменения запрещены.')
            if enabled and status in ('blocked','retry_unblock'):
                network=ipaddress.ip_network(v['address'])
                if any(network.overlaps(ipaddress.ip_network(a)) for k,ips in live.items() if k!=v['public'] for a in ips if ':' not in a): fail('Адрес уже занят; разблокировка остановлена.')
                if any(other!=uid and row['address']==v['address'] for other,row in doc['clients'].items()): fail('Адрес зарезервирован другим пользователем.')
                row=expected_peer(v,pub)
                names={'publickey':'PublicKey','presharedkey':'PresharedKey','advancedsecurity':'AdvancedSecurity','allowedips':'AllowedIPs'}
                extra='\n[Peer]\n'+''.join(names[k]+' = '+value+'\n' for k,value in row.items())
                v['access_op']='unblock'; self.save(p,doc)
                after=apply(raw,raw+('\n' if not raw.endswith('\n') else '')+extra,v['public'],v['address'],'add',v.get('advanced','absent'),self.call)
                if after.get(v['public'])!=(v['address'],): fail('Разблокировка не подтверждена.')
            elif not enabled and status in ('active','retry_block'):
                v['access_op']='block'; self.save(p,doc)
                after=apply(raw,remove_peer(raw,v['public']),v['public'],v['address'],'remove',v.get('advanced','absent'),self.call)
                if v['public'] in after: fail('Блокировка не подтверждена.')
            elif (enabled and status=='active') or (not enabled and status=='blocked'):
                pass # Proven replay of a completed operation after a Manager crash.
            else: fail('Завершите предыдущую операцию с ключом.')
            v['blocked']=not enabled; v.pop('access_op',None); v['pending']=False; self.save(p,doc)
    def legacy_name(self,uid):
        with self.lock() as p:
            return self._managed_target(self.load(p),uid)['name']
    def retirement_guard(self,uid):
        if not ID.fullmatch(uid):fail('Неверный идентификатор.')
        with self.lock() as p:
            doc=self.load(p)
            if uid in doc['clients']:
                v=self._managed_target(doc,uid)
                if not doc['template'] or not doc['template'].get('source_public'): fail('Не подтверждён исходный профиль Wi-Fi.')
                return {'wifi':fingerprint(v['public']),'server':fingerprint(doc['template']['server'])}
    def retire(self,uid,check_only=False,allow_absent=True,binding=None):
        if not ID.fullmatch(uid): fail('Неверный идентификатор.')
        with self.lock(mutate=not check_only) as p:
            doc=self.load(p); raw,_,live,pub,_=read_server(self.call)
            self.call('test','!','-d','/opt/amnezia/awg/.obhodus-manager-lock')
            if binding and binding.get('server') and binding['server']!=fingerprint(pub):
                fail('Сервер Wi-Fi изменился.')
            if uid not in doc['clients']:
                if binding and binding.get('wifi') in {fingerprint(k) for k in live}:
                    fail('Профиль ещё есть на сервере.')
                if allow_absent:return
                fail('Ключ не найден.')
            v=self._managed_target(doc,uid)
            if binding and binding.get('wifi')!=fingerprint(v['public']):fail('Профиль Wi-Fi изменился.')
            present=exact_managed(raw,v,live,pub)
            if check_only:fail('Управляемая запись Wi-Fi ещё существует.')
            if present:
                after=apply(raw,remove_peer(raw,v['public']),v['public'],v['address'],'remove',v.get('advanced','absent'),self.call)
                if v['public'] in after: fail('Отзыв не подтверждён.')
            del doc['clients'][uid];self.save(p,doc)
    def revoke(self,uid):
        return self.retire(uid,allow_absent=False)

if __name__=='__main__':
    if sys.argv[1:]!=['seed-template'] or os.geteuid()!=0:
        print('Допустима только локальная настройка root: seed-template.',file=sys.stderr);sys.exit(2)
    try:
        raw=sys.stdin.buffer.read(20001)
        if len(raw)>20000:fail('Данные настройки слишком большие.')
        def unique(pairs):
            obj={}
            for k,v in pairs:
                if k in obj:fail('Повторяющийся параметр настройки.')
                obj[k]=v
            return obj
        changed=Manager(Path('/var/lib/obhodus-manager')).seed_template(json.loads(raw,object_pairs_hook=unique))
        print('WI-FI TEMPLATE READY' if changed else 'WI-FI TEMPLATE ALREADY READY')
    except AwgError as e:
        print('WI-FI TEMPLATE NOT SAVED: '+str(e),file=sys.stderr);sys.exit(1)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):
        print('WI-FI TEMPLATE NOT SAVED: Проверка не завершена.',file=sys.stderr);sys.exit(1)

qr_payload = Manager.make_qr
