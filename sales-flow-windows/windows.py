"""Install into a protected Program Files directory. No passwords in the service command line."""
import multiprocessing
if __name__=='__main__':
    multiprocessing.freeze_support()

import asyncio
import ctypes
import hmac
import http.client
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
import webbrowser

import servicemanager
import win32api
import win32con
import win32security
import win32service as svc
import win32serviceutil

from control import sign, ticket
from upgrade import snapshot, check_plain
from server import LOCAL, serve

SERVICE = 'SalesFlowSearch'
ROOT = Path(sys.executable).resolve().parent
DATA = ROOT / 'State'
KEY = ROOT / 'Control' / 'entry.key'
SC = str(Path(win32api.GetSystemDirectory()) / 'sc.exe')


def secret():
    key = KEY.read_bytes()
    if len(key) != 32:
        raise ValueError('key')
    return key


class Service(win32serviceutil.ServiceFramework):
    _svc_name_ = SERVICE
    _svc_display_name_ = 'Sales Flow Search'

    def __init__(self, args):
        super().__init__(args)
        self.stop_event = threading.Event()

    def SvcStop(self):
        self.ReportServiceStatus(svc.SERVICE_STOP_PENDING, waitHint=15000)
        self.stop_event.set()

    SvcShutdown = SvcStop

    def SvcDoRun(self):
        try:
            asyncio.run(serve(DATA, secret(), self.stop_event))
        except Exception as exc:
            servicemanager.LogErrorMsg('Sales Flow: failed to start ('+type(exc).__name__+')')
            os._exit(1)


def sc(*args):
    subprocess.run([SC,*args],check=True,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)


def status():
    try:
        return win32serviceutil.QueryServiceStatus(SERVICE)[1]
    except win32api.error as exc:
        if exc.winerror == 1060:
            return None
        raise


def stopped():
    try:
        manager=svc.OpenSCManager(None,None,svc.SC_MANAGER_CONNECT)
        try:
            handle=svc.OpenService(manager,SERVICE,svc.SERVICE_QUERY_STATUS)
            try:
                return svc.QueryServiceStatus(handle)[1] == svc.SERVICE_STOPPED
            finally:
                svc.CloseServiceHandle(handle)
        finally:
            svc.CloseServiceHandle(manager)
    except win32api.error:
        return False


def stop():
    if status() not in (None,svc.SERVICE_STOPPED,svc.SERVICE_STOP_PENDING):
        sc('stop',SERVICE)
    for _ in range(120):
        if status() in (None,svc.SERVICE_STOPPED):
            return
        time.sleep(.25)
    raise RuntimeError('stop')


def permissions(path, grants):
    if path.is_symlink() or path.is_junction():
        raise ValueError('reparse')
    path.mkdir(exist_ok=True)
    acl = win32security.ACL()
    for principal, mask in grants:
        acl.AddAccessAllowedAceEx(win32security.ACL_REVISION,3,mask,principal)
    # DACL_SECURITY_INFORMATION | PROTECTED_DACL_SECURITY_INFORMATION.
    win32security.SetNamedSecurityInfo(str(path),win32security.SE_FILE_OBJECT,
        win32security.DACL_SECURITY_INFORMATION | win32security.PROTECTED_DACL_SECURITY_INFORMATION,
        None,None,acl,None)


def install():
    stop()
    check_plain(ROOT)
    base=[(win32security.ConvertStringSidToSid(s),0x1f01ff) for s in ('S-1-5-18','S-1-5-32-544')]
    # No migration, key rotation or service start unless the old state can
    # first be read and snapshotted. Only admins and SYSTEM can read a backup.
    permissions(ROOT/'Backups',base)
    snapshot(ROOT)
    if status() is None:
        manager=svc.OpenSCManager(None,None,svc.SC_MANAGER_CREATE_SERVICE)
        try:
            handle=svc.CreateService(manager,SERVICE,Service._svc_display_name_,svc.SERVICE_ALL_ACCESS,
                svc.SERVICE_WIN32_OWN_PROCESS,svc.SERVICE_AUTO_START,svc.SERVICE_ERROR_NORMAL,
                '"'+sys.executable+'" service',None,0,None,r'NT AUTHORITY\LocalService',None)
            svc.CloseServiceHandle(handle)
        finally:
            svc.CloseServiceHandle(manager)
    else:
        sc('config',SERVICE,'binPath=','"'+sys.executable+'" service','start=','auto',
           'obj=',r'NT AUTHORITY\LocalService')
    sc('sidtype',SERVICE,'unrestricted')
    sc('failure',SERVICE,'reset=','86400','actions=','restart/10000/restart/30000/restart/60000')
    # Also recover unexpected nonzero service exits; a normal intentional Stop remains stopped.
    sc('failureflag',SERVICE,'1')
    sid=win32security.LookupAccountName(None,'NT SERVICE\\'+SERVICE)[0]
    tok=win32security.OpenProcessToken(win32api.GetCurrentProcess(),win32con.TOKEN_QUERY)
    user=win32security.GetTokenInformation(tok,win32security.TokenUser)[0]
    permissions(DATA,base+[(sid,0x1301bf)])
    permissions(KEY.parent,base+[(sid,0x1200a9),(user,0x1200a9)])
    stage=KEY.with_suffix('.next')
    stage.unlink(missing_ok=True)
    with stage.open('xb') as f:
        f.write(secrets.token_bytes(32))
        f.flush()
        os.fsync(f.fileno())
    prior=KEY.read_bytes() if KEY.is_file() else None
    os.replace(stage,KEY)
    try:
        sc('start',SERVICE)
        launch(True)
    except Exception:
        # Never leave a failed upgrade running with an unverified panel.
        stop()
        if prior is not None:
            with stage.open('xb') as f:
                f.write(prior)
                f.flush()
                os.fsync(f.fileno())
            os.replace(stage,KEY)
        raise


def get(method,path,data=None,token=None):
    con=http.client.HTTPConnection('127.0.0.1',LOCAL,timeout=2)
    try:
        headers={'Content-Type':'application/json'}
        if token:
            headers['Authorization']='Bearer '+token
        con.request(method,path,body=json.dumps(data).encode() if data else None,headers=headers)
        response=con.getresponse()
        if response.status!=200:
            raise ConnectionError('http')
        return response.read(4*1024*1024)
    finally:
        con.close()


def check_runtime():
    # Offline probe of the packaged dependencies. No Telegram requests.
    from telethon import TelegramClient, events
    from telethon.sessions import MemorySession
    import segno
    import ssl
    context = ssl.create_default_context()
    if not context.check_hostname or context.verify_mode != ssl.CERT_REQUIRED:
        raise RuntimeError('tls')
    import io
    async def offline():
        client = TelegramClient(MemorySession(),1,'0'*32)
        if client.is_connected():
            raise RuntimeError('unexpected network in offline probe')
        events.NewMessage()
        await client.disconnect()
    asyncio.run(offline())
    buf=io.BytesIO()
    segno.make('sales-flow-offline-check',error='m').save(buf,kind='svg')
    from importlib.util import find_spec
    if getattr(sys,'frozen',False) and any(find_spec(name) is not None for name in ('PIL.ImageMath','PIL._imagingmath')):
        raise RuntimeError('unused arithmetic decoder included')
    from work_media import render
    from PIL import Image
    image=Image.new('RGB',(140,200),'white')
    for fmt,mime,count in [('PNG','image/png',2),('PDF','application/pdf',3)]:
        src=io.BytesIO()
        image.save(src,format=fmt)
        if len(render(src.getvalue(),mime))!=count:
            raise RuntimeError('preview')
    if b'<svg' not in buf.getvalue():
        raise RuntimeError('qr')


def launch(probe):
    key=secret()
    for _ in range(60):
        nonce=secrets.token_hex(24)
        try:
            if not hmac.compare_digest(get('GET','/proof/'+nonce),sign(key,'server:'+nonce).encode()):
                raise ValueError('proof')
            break
        except (OSError,http.client.HTTPException):
            time.sleep(.35)
    else:
        raise TimeoutError('service')
    if probe:
        token=json.loads(get('POST','/api/auth',{'value':ticket(key)}))['token']
        data=json.loads(get('GET','/api/state',token=token))
        if 'telegram' not in data or 'sources' not in data:
            raise RuntimeError('probe')
        for path,marker in (('/',b'Sales Flow'),('/app.js',b'function dashboard('),
                            ('/style.css',b'.hero'),('/icon.svg',b'<svg')):
            if marker not in get('GET',path):
                raise RuntimeError('ui')
        check_runtime()
    else:
        os.startfile('http://127.0.0.1:'+str(LOCAL)+'/#'+ticket(key))


def main(op):
    if op=='service':
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(Service)
        servicemanager.StartServiceCtrlDispatcher()
    elif op=='install':
        install()
    elif op in ('stop','remove'):
        stop()
        if op=='remove' and status() is not None:
            sc('delete',SERVICE)
    elif op in ('open','--probe'):
        if op=='open' and stopped():
            # A stopped service may be intentional. Never restart it silently.
            if ctypes.windll.user32.MessageBoxW(None,
                    'Служба Sales Flow остановлена. Запустить её сейчас?', 'Sales Flow', 36) != 6:
                return
            result = ctypes.windll.shell32.ShellExecuteW(None, 'runas', SC,
                         'start '+SERVICE, str(ROOT), 0)
            if result <= 32:
                return
        launch(op=='--probe')
    else:
        raise ValueError('unknown action')


if __name__=='__main__':
    op=sys.argv[1] if len(sys.argv)>1 else 'open'
    try:
        main(op)
    except Exception as e:
        if op=='open':
            ctypes.windll.user32.MessageBoxW(None,
              'Не удалось открыть сервер Sales Flow. Проверьте службу Sales Flow Search и запустите ярлык из учётной записи, установившей программу.',
              'Sales Flow',16)
        elif op in ('install','stop','remove') and ctypes.windll.shell32.IsUserAnAdmin():
            import traceback
            lines=[Path(x.filename).name+':'+str(x.lineno) for x in traceback.extract_tb(e.__traceback__)]
            (ROOT/'setup-error.log').write_text(op+' '+type(e).__name__+' '+str(getattr(e,'winerror',''))+' '+','.join(lines),encoding='utf-8')
        sys.exit(1)
