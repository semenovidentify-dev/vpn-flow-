"""One user, two independent credentials. Metadata only; protocol stores remain authoritative."""
import hashlib,stat,contextlib,fcntl,json,os,re,uuid,subprocess
from pathlib import Path
import awg_manager as awg
ID=re.compile(r'[0-9a-f]{32}\Z')
MODES={'both':('lte','wifi'),'lte':('lte',),'wifi':('wifi',)}
class PairError(ValueError): pass

def records(state):
    p=Path(state)/'paired-users.json'
    try:
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode) or os.fstat(f.fileno()).st_mode&0o077:raise PairError('Небезопасное хранилище пользователей.')
            raw=f.read(1024*1024+1)
        if len(raw)>1024*1024:raise PairError('Хранилище пользователей слишком большое.')
        data=json.loads(raw)
    except FileNotFoundError:return {}
    if not isinstance(data,dict): raise PairError('Хранилище пользователей повреждено.')
    for k,row in data.items():
        if not ID.fullmatch(k) or not isinstance(row,dict) or set(row)!={'request','name','mode','owner','tested','lte','wifi'} or not isinstance(row.get('name'),str) or not 1<=len(row['name'])<=80 or any(ord(c)<32 for c in row['name']) or not isinstance(row.get('request'),str) or not ID.fullmatch(row['request']) or row['mode'] not in MODES or type(row['owner']) is not bool or type(row['tested']) is not bool or any(row[t] not in ('not_requested','pending','ready') for t in ('lte','wifi')): raise PairError('Хранилище пользователей повреждено.')
        if any((row[t]!='not_requested')!=(t in MODES[row['mode']]) for t in ('lte','wifi')) or (row['owner'] and row['mode']!='both'):
            raise PairError('Несогласованный тип доступа.')
    if len({r['request'] for r in data.values()})!=len(data):
        raise PairError('Повторяющийся запрос создания.')
    return data

def deletions(state):
    # Compatibility journal. Confirmed deletions keep no display name or plaintext request ID.
    p=Path(state)/'paired-deletions.json'
    try:
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode) or os.fstat(f.fileno()).st_mode&0o077:raise PairError('Небезопасный журнал удаления.')
            raw=f.read(1024*1024+1)
        if len(raw)>1024*1024:raise PairError('Журнал удаления слишком большой.')
        data=json.loads(raw)
    except FileNotFoundError:return {}
    if not isinstance(data,dict):raise PairError('Журнал удаления повреждён.')
    for uid,d in data.items():
        if not ID.fullmatch(uid) or not isinstance(d,dict) or set(d)!={'phase','lte','wifi','reserve'} or d['phase'] not in ('pending','archived') or any(d[t] not in ('pending','absent','not_requested') for t in ('lte','wifi')) or d['reserve'] not in ('unverified','confirmed','mismatch','not_requested'):
            raise PairError('Журнал удаления повреждён.')
        # 1.3.32 incorrectly hid this state. Normalize on read, without any
        # server writes or silent re-execution during upgrade or startup.
        if d['phase']=='archived' and (d['reserve'] in ('unverified','mismatch') or 'pending' in (d['lte'],d['wifi'])):
            d['phase']='pending'
    return data

def digest(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()

def receipts(state):
    # No names or credentials. Active fingerprints bind a retry to the same
    # credential even if the corresponding local record disappears mid-request.
    try:
        fd=os.open(Path(state)/'paired-receipts.json',os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    except FileNotFoundError:
        return {}
    with os.fdopen(fd,'rb') as f:
        info=os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode&0o077 or info.st_size>4*1024*1024:
            raise PairError('Проверьте журнал запросов.')
        rows=json.load(f)
    if not isinstance(rows,dict):
        raise PairError('Журнал запросов повреждён.')
    for uid,r in rows.items():
        if not ID.fullmatch(uid) or not isinstance(r,dict) or not set(r)<={'request','wifi','lte','server'} or not all(isinstance(v,str) and re.fullmatch('[a-f0-9]{64}',v) for v in r.values()):
            raise PairError('Запись журнала повреждена.')
    return rows

def deleting(state,uid):return uid in deletions(state)

def protected(state,uid): return bool(records(state).get(uid,{}).get('owner'))
def pending(state,uid,side): return records(state).get(uid,{}).get(side)=='pending'
def migration_gate(state):
    owners=[r for r in records(state).values() if r['owner']]
    return not owners or any(r['tested'] for r in owners)

class Registry:
    def __init__(self,state,lte,wifi): self.state=Path(state);self.lte=lte;self.wifi=wifi
    @contextlib.contextmanager
    def lock(self):
        # Shared upgrade fence prevents metadata or credentials created during rollback window.
        upgrade=self.state/'awg-manager';upgrade.mkdir(mode=0o700,exist_ok=True)
        if upgrade.is_symlink() or upgrade.stat().st_mode&0o077: raise PairError('Небезопасное хранилище.')
        fd=os.open(upgrade/'upgrade.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            try:fcntl.flock(fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
            except BlockingIOError:raise PairError('Обновление панели. Повторите позже.')
            lockfd=os.open(self.state/'paired-users.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
            try:
                awg.bounded_lock(lockfd,6); yield
            finally:os.close(lockfd)
        finally:os.close(fd)
    def save(self,data): awg.atomic(self.state/'paired-users.json',json.dumps(data,ensure_ascii=False))
    def _store_receipts(self,ledger):
        raw=json.dumps(ledger,separators=(',',':'))
        if len(raw)>4*1024*1024:raise PairError('Журнал запросов заполнен.')
        awg.atomic(self.state/'paired-receipts.json',raw)

    def _bind(self,ledger,uid,row,side,already_absent=False):
        # Validate before changing either store. Never infer identity by name or IP.
        binding=ledger.setdefault(uid,{})
        if side=='wifi':
            found=self.wifi.retirement_guard(uid)
        else:
            guard=getattr(self.lte,'retirement_guard',None)
            found=guard(uid) if guard else None
        if found:
            if already_absent and side not in binding:
                raise PairError('Профиль появился снова. Нужна проверка сервера.')
            for field,value in found.items():
                if binding.setdefault(field,value)!=value:
                    raise PairError('Идентификатор профиля изменился. Нужна проверка сервера.')
        return binding

    def verify_identity(self,uid,row,chosen):
        ledger=receipts(self.state)
        known=ledger.get(uid,{})
        if known.get('request') and known['request']!=digest(row['request']):
            raise PairError('Карточка изменилась. Обновите список.')
        for side in chosen:
            if side not in MODES[row['mode']]:
                raise PairError('Профиль не входит в доступ пользователя.')
            # Existing rows from older versions have no fingerprints. Do not write during export.
            if side in known:self._bind(ledger,uid,row,side)

    def _checked_id(self,data,uid,allow_deleting=False):
        if not isinstance(uid,str) or not ID.fullmatch(uid) or uid not in data: raise PairError('Пользователь не найден.')
        if not allow_deleting and deleting(self.state,uid):raise PairError('Пользователь удаляется или удалён. Повторный выпуск запрещён.')
        return data[uid]
    def _run(self,data,uid,row):
        # Never nest the independent protocol mutation locks. Record successful side before attempting the other.
        outcomes={}
        for side in MODES[row['mode']]:
            if row[side]=='ready': continue  # never recreate a previously revoked credential
            try:
                if side=='lte': self.lte.issue(uid,row['name'])
                else:self.wifi.resume_create(row['name'],uid)
                ledger=receipts(self.state)
                self._bind(ledger,uid,row,side)
                ledger[uid]['request']=digest(row['request'])
                self._store_receipts(ledger)
                row[side]='ready';self.save(data);outcomes[side]='ready'
            except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as e:
                row[side]='pending'
                # A partially applied side remains pending on same UUID; never rollback the other side.
                outcomes[side]='pending'
        return {'id':uid,'lte':row['lte'],'wifi':row['wifi'],'owner':row['owner'],'outcomes':outcomes}
    def issue(self,request,name,mode,owner):
        if not isinstance(request,str) or not ID.fullmatch(request) or not isinstance(name,str) or not 1<=len(name.strip())<=80 or any(ord(c)<32 for c in name) or mode not in MODES or type(owner)!=bool or (owner and mode!='both'): raise PairError('Укажите имя и тип доступа.')
        name=name.strip()
        with self.lock():
            data=records(self.state);found=[(uid,row) for uid,row in data.items() if row['request']==request]
            if found:
                uid,row=found[0]
                self._checked_id(data,uid)
                if (row['name'],row['mode'],row['owner'])!=(name,mode,owner):raise PairError('Запрос уже использован.')
                return self._run(data,uid,row)
            ledger=receipts(self.state)
            if any(r.get('request')==digest(request) for r in ledger.values()):
                raise PairError('Запрос уже завершён. Создайте новый доступ.')
            history=deletions(self.state)
            if len(data)>=1500:raise PairError('Достигнут лимит пользователей.')
            if owner and any(r['owner'] for r in data.values()):raise PairError('Новый доступ владельца уже создан. Откройте его карточку.')
            # Both initial preflights are read-only; don't issue half the requested set if setup is already missing.
            if 'lte' in MODES[mode]:self.lte.preflight()
            if 'wifi' in MODES[mode]:self.wifi.issue_preflight()
            while True:
                uid=uuid.uuid4().hex
                if uid not in data and uid not in history and uid not in ledger and ('lte' not in MODES[mode] or not self.lte.has(uid)) and ('wifi' not in MODES[mode] or not self.wifi.has_client(uid)):break
            row={'request':request,'name':name,'mode':mode,'owner':owner,'tested':False,'lte':'pending' if 'lte' in MODES[mode] else 'not_requested','wifi':'pending' if 'wifi' in MODES[mode] else 'not_requested'}
            data[uid]=row;self.save(data)
            return self._run(data,uid,row)
    def retry(self,uid):
        with self.lock():
            data=records(self.state);row=self._checked_id(data,uid)
            return self._run(data,uid,row)
    def unified(self,uid,subset=None):
        # No writes or credential creation. Every request revalidates the live sides.
        import base64
        with self.lock():
            row=self._checked_id(records(self.state),uid)
            chosen=MODES[row['mode']]
            if subset is not None:
                if subset not in chosen:raise PairError('Подключение не входит в доступ пользователя.')
                chosen=(subset,)
            if any(row[t]!='ready' for t in chosen):
                raise PairError('Завершите выпуск всех выбранных подключений.')
            self.verify_identity(uid,row,chosen)
            data={'v':1}
            try:
                if 'lte' in chosen:data['lte']=self.lte.authoritative_export(uid)
                if 'wifi' in chosen:
                    try:data['wifi']=self.wifi.export(uid)
                    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
                        raise PairError('Wi-Fi не подтверждён сервером. Проверьте конфигурацию Wi-Fi.') from None
                if 'lte' in chosen and 'wifi' in chosen and getattr(self.lte,'validate_export',self.lte.authoritative_export)(uid)!=data['lte']:
                    raise ValueError()
                if any(not isinstance(data[t],str) or not data[t] for t in chosen):raise ValueError()
                raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode('utf-8')
                if len(raw)>12288:raise ValueError()
                return 'obhodus://import/v1/'+base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=')
            except PairError:raise
            except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
                raise PairError('Доступ не подтверждён. Проверьте Wi-Fi и синхронизацию выбранных комнат LTE.') from None
    def lte_export(self,uid):
        with self.lock():
            row=self._checked_id(records(self.state),uid)
            self.verify_identity(uid,row,('lte',))
            if row['lte']!='ready':raise PairError('Завершите выпуск LTE-доступа.')
            return self.lte.authoritative_export(uid)
    def attest(self,uid):
        with self.lock():
            data=records(self.state);row=self._checked_id(data,uid)
            if not row['owner'] or row['mode']!='both' or row['lte']!='ready' or row['wifi']!='ready':raise PairError('Сначала выпустите оба доступа владельца.')
            # Server proof of active access plus explicit human attestation of real device connectivity.
            self.verify_identity(uid,row,('lte','wifi'))
            self.lte.live_export(uid);self.wifi.export(uid)
            row['tested']=True;self.save(data)
    def migration_allowed(self):
        owners=[(uid,row) for uid,row in records(self.state).items() if row['owner']]
        if not owners:return True # ordinary legacy management, no migration started
        for uid,row in owners:
            if not row['tested']:continue
            try:self.verify_identity(uid,row,('lte','wifi'));self.lte.live_export(uid);self.wifi.export(uid);return True
            except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):pass
        return False
    def _save_deletions(self,data):
        raw=json.dumps(data,separators=(',',':'))
        if len(raw)>1024*1024:raise PairError('Журнал удаления заполнен.')
        awg.atomic(self.state/'paired-deletions.json',raw)

    def delete(self,uid,check_only=False,legacy_side=None):
        if not isinstance(uid,str) or not ID.fullmatch(uid):
            raise PairError('Неверный пользователь.')
        with self.lock():
            data=records(self.state)
            history=deletions(self.state)
            ledger=receipts(self.state)
            entry=history.get(uid)
            if uid not in data and entry and entry['phase']=='archived':
                if (entry['lte']=='absent' and self.lte.has(uid)) or (entry['wifi']=='absent' and self.wifi.has_client(uid)):
                    raise PairError('Идентификатор снова встречается на сервере. Изменения заблокированы.')
                return {'archived':True,'ok':True,'message':'Удаление уже подтверждено.',**entry}
            legacy=legacy_side is not None
            if legacy:
                # Promote only the explicitly selected, single managed ID. Never
                # join by display name or derive a key from an untracked peer.
                if legacy_side not in ('lte','wifi') or uid in data or entry or uid in ledger or check_only:
                    raise PairError('Используйте карточку пользователя.')
                if not self.migration_allowed():raise PairError('Сначала проверьте оба профиля владельца.')
                if len(data)>=1500:raise PairError('Достигнут лимит пользователей.')
                if legacy_side=='lte':
                    if self.wifi.has_client(uid):raise PairError('Идентификатор также найден в Wi-Fi.')
                    name=self.lte.legacy_name(uid)
                else:
                    if self.lte.has(uid):raise PairError('Идентификатор также найден в LTE.')
                    name=self.wifi.legacy_name(uid)
                if not isinstance(name,str) or not 1<=len(name)<=80 or any(ord(c)<32 for c in name):raise PairError('Недопустимое имя.')
                data[uid]={'request':uuid.uuid4().hex,'name':name,'mode':legacy_side,'owner':False,'tested':False,
                           'lte':'ready' if legacy_side=='lte' else 'not_requested',
                           'wifi':'ready' if legacy_side=='wifi' else 'not_requested'}
            row=self._checked_id(data,uid,allow_deleting=True)
            if row['owner']:raise PairError('Профиль владельца защищён от удаления.')
            if check_only and not entry:raise PairError('Нет запроса удаления для проверки.')
            if entry and entry['phase']=='archived':
                # A verified 1.3.32 archive can be cleaned only by checking it.
                check_only=True
            retry=entry is not None
            if entry is None:
                entry={'phase':'pending','reserve':'unverified' if row['lte']!='not_requested' else 'not_requested'}
                for side in ('lte','wifi'):
                    entry[side]='pending' if side in MODES[row['mode']] else 'not_requested'
            if any((entry[t]!='not_requested')!=(t in MODES[row['mode']]) for t in ('lte','wifi')):
                raise PairError('Тип доступа в журнале не совпадает с карточкой.')
            # Preflight uses local records only. A protected source or changed
            # identity stops both protocols before the first destructive action.
            unavailable=set()
            for side in MODES[row['mode']]:
                try:self._bind(ledger,uid,row,side,entry[side]=='absent')
                except (OSError,subprocess.SubprocessError):
                    # An unavailable store cannot be treated as an empty one.
                    # Only continue on the independently bound, non-owner side.
                    if not any(t in ledger.get(uid,{}) for t in MODES[row['mode']] if t!=side):raise
                    unavailable.add(side)
            binding=ledger[uid]
            if binding.setdefault('request',digest(row['request']))!=digest(row['request']):
                raise PairError('Запрос не совпадает с карточкой.')
            if legacy:
                if legacy_side not in binding:raise PairError('Профиль больше не найден.')
                self.save(data)
            self._store_receipts(ledger)
            entry['phase']='pending'
            history[uid]=entry
            self._save_deletions(history)
            errors=[]
            for side in MODES[row['mode']]:
                try:
                    if side=='lte':entry['reserve']='unverified'
                    if side in unavailable:raise PairError('Профиль недоступен.')
                    if side=='lte':
                        proof=self.lte.retire(uid,check_only=check_only,retry=retry)
                        if proof in ('confirmed','mismatch'):entry['reserve']=proof
                        if proof!='confirmed':
                            errors.append('Контур.Толк не подтвердил отзыв.' if proof!='mismatch' else 'Список ключей Контур.Толка не совпадает.')
                    else:
                        # 1.3.32 records of an already acknowledged removal lack
                        # a fingerprint. Never guess a live peer by display name.
                        self.wifi.retire(uid,check_only=check_only,binding=binding,
                            allow_absent=(row['wifi']=='pending' or entry['wifi']=='absent' or 'wifi' in binding))
                    entry[side]='absent'
                except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
                    entry[side]='pending'
                    errors.append(('МТС Линк' if side=='lte' else 'Wi-Fi')+' не подтвердил удаление.')
                self._save_deletions(history)
            complete=not errors and all(entry[t]=='absent' for t in MODES[row['mode']]) and (
                entry['reserve']=='confirmed' if 'lte' in MODES[row['mode']] else entry['reserve']=='not_requested')
            if complete:
                # The receipt is durable before forgetting PII. A crash between
                # files leaves at most a checkable archive, never a reusable ID.
                entry['phase']='archived'
                self._save_deletions(history)
                del data[uid]
                self.save(data)
                ledger[uid]={'request':binding['request']}
                self._store_receipts(ledger)
            msg='Пользователь удалён. Отзыв подтверждён.' if complete else ' '.join(errors or ['Удаление не завершено.'])
            return {'ok':complete,'archived':complete,'message':msg,**entry}

    def verify_deletion(self,uid):
        return self.delete(uid,check_only=True)

    def status(self):
        data=records(self.state);history=deletions(self.state)
        return [{'id':uid,'name':r['name'],'mode':r['mode'],'owner':r['owner'],'tested':r['tested'],'lte':r['lte'],'wifi':r['wifi'],**({'deletion':history[uid]} if uid in history else {})} for uid,r in data.items() if history.get(uid,{}).get('phase')!='archived']

    def archived(self):
        data=records(self.state);history=deletions(self.state)
        return [{'id':uid,'name':data[uid]['name'],'reserve':e['reserve']} for uid,e in history.items() if uid in data and e['phase']=='archived']
