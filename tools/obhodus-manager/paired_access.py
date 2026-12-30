"""One user, two independent credentials. Metadata only; protocol stores remain authoritative."""
import contextlib,fcntl,json,os,re,uuid,subprocess
from pathlib import Path
import awg_manager as awg
ID=re.compile(r'[0-9a-f]{32}\Z')
MODES={'both':('lte','wifi'),'lte':('lte',),'wifi':('wifi',)}
class PairError(ValueError): pass

def records(state):
    p=Path(state)/'paired-users.json'
    try:
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,'rb') as f:
            if os.fstat(f.fileno()).st_mode&0o077:raise PairError('Небезопасное хранилище пользователей.')
            raw=f.read(1024*1024+1)
        if len(raw)>1024*1024:raise PairError('Хранилище пользователей слишком большое.')
        data=json.loads(raw)
    except FileNotFoundError:return {}
    if not isinstance(data,dict): raise PairError('Хранилище пользователей повреждено.')
    for k,row in data.items():
        if not ID.fullmatch(k) or not isinstance(row,dict) or set(row)!={'request','name','mode','owner','tested','lte','wifi'} or not ID.fullmatch(row['request']) or row['mode'] not in MODES or type(row['owner']) is not bool or type(row['tested']) is not bool or any(row[t] not in ('not_requested','pending','ready') for t in ('lte','wifi')): raise PairError('Хранилище пользователей повреждено.')
    return data

def deletions(state):
    # Metadata/tombstones only; keep original paired records and request IDs.
    p=Path(state)/'paired-deletions.json'
    try:
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,'rb') as f:
            if os.fstat(f.fileno()).st_mode&0o077:raise PairError('Небезопасный журнал удаления.')
            raw=f.read(1024*1024+1)
        if len(raw)>1024*1024:raise PairError('Журнал удаления слишком большой.')
        data=json.loads(raw)
    except FileNotFoundError:return {}
    if not isinstance(data,dict):raise PairError('Журнал удаления повреждён.')
    for uid,d in data.items():
        if not ID.fullmatch(uid) or not isinstance(d,dict) or set(d)!={'phase','lte','wifi','reserve'} or d['phase'] not in ('pending','archived') or any(d[t] not in ('pending','absent','not_requested') for t in ('lte','wifi')) or d['reserve'] not in ('unverified','confirmed','mismatch','not_requested'):
            raise PairError('Журнал удаления повреждён.')
    return data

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
                fcntl.flock(lockfd,fcntl.LOCK_EX); yield
            finally:os.close(lockfd)
        finally:os.close(fd)
    def save(self,data): awg.atomic(self.state/'paired-users.json',json.dumps(data,ensure_ascii=False))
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
            if len(data)>=1500:raise PairError('Достигнут лимит пользователей.')
            if owner and any(r['owner'] for r in data.values()):raise PairError('Новый доступ владельца уже создан. Откройте его карточку.')
            # Both initial preflights are read-only; don't issue half the requested set if setup is already missing.
            if 'lte' in MODES[mode]:self.lte.preflight()
            if 'wifi' in MODES[mode]:self.wifi.issue_preflight()
            while True:
                uid=uuid.uuid4().hex
                if uid not in data and ('lte' not in MODES[mode] or not self.lte.has(uid)) and ('wifi' not in MODES[mode] or not self.wifi.has_client(uid)):break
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
                if subset!='wifi' or 'wifi' not in chosen:raise PairError('Wi-Fi не входит в доступ пользователя.')
                chosen=('wifi',)
            if any(row[t]!='ready' for t in chosen):
                raise PairError('Завершите выпуск всех выбранных подключений.')
            data={'v':1}
            try:
                if 'lte' in chosen:data['lte']=self.lte.authoritative_export(uid)
                if 'wifi' in chosen:
                    try:data['wifi']=self.wifi.export(uid)
                    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
                        raise PairError('Wi-Fi не подтверждён сервером. Проверьте конфигурацию Wi-Fi.') from None
                if 'lte' in chosen and 'wifi' in chosen and self.lte.authoritative_export(uid)!=data['lte']:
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
            if row['lte']!='ready':raise PairError('Завершите выпуск LTE-доступа.')
            return self.lte.authoritative_export(uid)
    def attest(self,uid):
        with self.lock():
            data=records(self.state);row=self._checked_id(data,uid)
            if not row['owner'] or row['mode']!='both' or row['lte']!='ready' or row['wifi']!='ready':raise PairError('Сначала выпустите оба доступа владельца.')
            # Server proof of active access plus explicit human attestation of real device connectivity.
            self.lte.live_export(uid);self.wifi.export(uid)
            row['tested']=True;self.save(data)
    def migration_allowed(self):
        owners=[(uid,row) for uid,row in records(self.state).items() if row['owner']]
        if not owners:return True # ordinary legacy management, no migration started
        for uid,row in owners:
            if not row['tested']:continue
            try:self.lte.live_export(uid);self.wifi.export(uid);return True
            except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):pass
        return False
    def _save_deletions(self,data):
        awg.atomic(self.state/'paired-deletions.json',json.dumps(data,ensure_ascii=False))
    def _finish_deletion(self,uid,row,history,entry,check_only=False,retry=False):
        errors=[]
        # Independent protocol stores; don't nest their mutation locks.
        for side in MODES[row['mode']]:
            try:
                if side=='lte':
                    reserve=self.lte.retire(uid,check_only=check_only,retry=retry)
                    entry['lte']='absent';entry['reserve']=reserve
                    if reserve=='mismatch':errors.append('Контур.Толк: текущий список ключей не совпадает. Повторите проверку позже.')
                else:
                    self.wifi.retire(uid,check_only=check_only);entry['wifi']='absent'
            except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):
                entry[side]='pending'
                errors.append(('LTE: ' if side=='lte' else 'Wi-Fi: ')+'Удаление не подтверждено. Повторите позже.')
            self._save_deletions(history)
        complete=all(entry[t] in ('absent','not_requested') for t in ('lte','wifi')) and entry['reserve']!='mismatch'
        entry['phase']='archived' if complete else 'pending';self._save_deletions(history)
        msg=('Пользователь удалён из списка. '+('Контур.Толк не подтвердил отзыв; запись сохранена в архиве.' if entry['reserve']=='unverified' else 'Управляемые ключи удалены.')) if complete else ' '.join(errors or ['Удаление не завершено. Повторите.'])
        return {'archived':complete,'message':msg,**entry}
    def delete(self,uid):
        with self.lock():
            row=self._checked_id(records(self.state),uid,allow_deleting=True)
            if row['owner']:raise PairError('Профиль владельца защищён от удаления.')
            history=deletions(self.state);entry=history.get(uid)
            if entry and entry['phase']=='archived':return {'archived':True,'message':'Пользователь уже удалён из списка.',**entry}
            # Guard original/source identities before touching either protocol.
            if row['lte']!='not_requested':self.lte.retirement_guard(uid)
            if row['wifi']!='not_requested':self.wifi.retirement_guard(uid)
            retry=entry is not None
            if entry is None:
                entry={'phase':'pending','lte':'pending' if row['lte']!='not_requested' else 'not_requested','wifi':'pending' if row['wifi']!='not_requested' else 'not_requested','reserve':'unverified' if row['lte']!='not_requested' else 'not_requested'}
                history[uid]=entry;self._save_deletions(history)
            return self._finish_deletion(uid,row,history,entry,retry=retry)
    def verify_deletion(self,uid):
        with self.lock():
            row=self._checked_id(records(self.state),uid,allow_deleting=True)
            if row['owner']:raise PairError('Профиль владельца защищён.')
            history=deletions(self.state);entry=history.get(uid)
            if not entry or entry['phase']!='archived':raise PairError('Нет архивного пользователя для проверки.')
            # Explicit verification is read-only for credentials. Reappearing peers
            # require a separate confirmed Delete action; never remove them here.
            return self._finish_deletion(uid,row,history,entry,check_only=True)
    def status(self):
        data=records(self.state);history=deletions(self.state)
        return [{'id':uid,'name':r['name'],'mode':r['mode'],'owner':r['owner'],'tested':r['tested'],'lte':r['lte'],'wifi':r['wifi'],**({'deletion':history[uid]} if uid in history else {})} for uid,r in data.items() if history.get(uid,{}).get('phase')!='archived']
    def archived(self):
        data=records(self.state);history=deletions(self.state)
        return [{'id':uid,'name':data[uid]['name'],'reserve':e['reserve']} for uid,e in history.items() if uid in data and e['phase']=='archived']
