#!/usr/bin/env python3
"""Optional outbound-only Telegram alerts. No VPN keys or user traffic sent."""
import argparse, getpass, ipaddress, json, os, re, secrets, socket, tempfile, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

TOKEN_RE=re.compile(r'[0-9]{5,20}:[A-Za-z0-9_-]{20,100}\Z')
CHAT_RE=re.compile(r'[1-9][0-9]{0,19}\Z')
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
def api(token,method,payload):
    if not TOKEN_RE.fullmatch(token) or method not in ('getUpdates','sendMessage'):
        raise ValueError('Invalid bot configuration')
    # Never include the credential-bearing URL or response in diagnostics.
    try:
        req=Request('https://api.telegram.org/bot'+token+'/'+method,
                    data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
        with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=8) as response:
            result=json.loads(response.read(1024*1024))
        if result.get('ok') is True: return result['result']
    except (OSError,ValueError,TypeError,KeyError,AttributeError): pass
    raise RuntimeError('Telegram API unavailable or rejected request')
def send(config,message):
    api(config['token'],'sendMessage',{'chat_id':config['chat'],'text':message,'link_preview_options':{'is_disabled':True}})
def write_private(path,data):
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.alerts-')
    try:
        with os.fdopen(fd,'w') as f:
            os.fchmod(f.fileno(),0o600)
            json.dump(data,f);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def load_config(root):
    try:
        p=root/'telegram-alerts.json'
        if p.is_symlink() or p.stat().st_mode & 0o077: return None
        c=json.loads(p.read_text())
        if not TOKEN_RE.fullmatch(c['token']) or not CHAT_RE.fullmatch(c['chat']): return None
        if c.get('target'): ipaddress.ip_address(c['target'])
        return c
    except (OSError,ValueError,KeyError,TypeError,AttributeError): return None
def configure(root,external=False):
    if os.geteuid()!=0: raise ValueError('Run as root')
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    token=getpass.getpass('BotFather token (hidden): ').strip()
    if not TOKEN_RE.fullmatch(token): raise ValueError('Invalid token')
    challenge='obhodus-'+secrets.token_hex(8)
    print('Send this exact message to your bot in a private Telegram chat: '+challenge)
    input('Then press Enter: ')
    updates=api(token,'getUpdates',{'limit':100,'timeout':0,'allowed_updates':['message']})
    chats={str(m['chat']['id']) for u in updates if isinstance(u,dict)
           for m in [u.get('message',{})] if m.get('text')==challenge and m.get('chat',{}).get('type')=='private' and m['chat'].get('id')}
    if len(chats)!=1: raise ValueError('Pairing message not found or ambiguous; retry')
    chat=chats.pop()
    if not CHAT_RE.fullmatch(chat): raise ValueError('Invalid chat')
    c={'token':token,'chat':chat}
    if external: c['target']=str(ipaddress.ip_address(input('VPS public IP: ').strip()))
    send(c,'Обходус · '+('внешний наблюдатель' if external else 'Manager')+' — тестовое уведомление')
    write_private(root/'telegram-alerts.json',c)
    print('Telegram configured; test message accepted.')
def billing_event(billing,today):
    due=billing.get('due')
    if not due: return None
    try: delta=(datetime.strptime(due,'%Y-%m-%d').date()-today).days
    except (ValueError,TypeError): return None
    stage=7 if 3<delta<=7 else 3 if 1<delta<=3 else 1 if delta==1 else 0 if delta==0 else -1 if delta<0 else None
    if stage is None: return None
    msg='Обходус · VPS Play2Go\n'+('Продление сегодня' if delta==0 else 'Дата продления прошла' if delta<0 else 'До продления: '+str(delta)+' дн.')+'\nУказанный срок: '+due
    if billing.get('amount'): msg+='\nСумма: '+billing['amount']+' ₽'
    service=billing.get('service','')
    if re.fullmatch('[1-9][0-9]{0,11}',service): msg+='\nhttps://play2go.cloud/me/virtual-services/'+service
    return due+':'+str(stage),msg
def transition(state,key,healthy,down_text,up_text,threshold=3):
    """Update consecutive observations; only mark a delivered transition after send."""
    if healthy is None: return None
    rec=state.setdefault(key,{'bad':0,'good':0,'alerted':False})
    if healthy:
        rec['good']=min(threshold,rec.get('good',0)+1);rec['bad']=0
        if rec.get('alerted') and rec['good']>=2: return False,up_text
    else:
        rec['bad']=min(threshold,rec.get('bad',0)+1);rec['good']=0
        if not rec.get('alerted') and rec['bad']>=threshold: return True,down_text
    return None
def tick(root,healthy=None,disk=None,billing=None,external=False,today=None,sender=send):
    config=load_config(root)
    if not config or bool(config.get('target'))!=external: return False
    p=root/'telegram-alert-state.json'
    try: state=json.loads(p.read_text())
    except (OSError,ValueError): state={}
    if not isinstance(state,dict): state={}
    previous=json.dumps(state,sort_keys=True)
    events=[]
    key='external' if external else 'vpn'
    ev=transition(state,key,healthy,
                  'Обходус · внешний HTTPS-порт VPS недоступен' if external else 'Обходус · связь с VPN-комнатой или API статистики недоступна',
                  'Обходус · внешний HTTPS-порт VPS снова доступен' if external else 'Обходус · связь с VPN-комнатой восстановлена')
    if ev: events.append((key,ev))
    if not external and disk is not None:
        ev=transition(state,'disk',False if disk>=85 else True if disk<=80 else None,
                      'Обходус · диск VPS заполнен на 85% или больше','Обходус · свободное место восстановлено',threshold=2)
        if ev: events.append(('disk',ev))
    bill=billing_event(billing or {},today or datetime.now(timezone.utc).date()) if not external else None
    if bill and state.get('billing')!=bill[0]: events.append(('billing',bill))
    # Bound network work: one combined message per tick, never poll Telegram.
    if events:
        try: sender(config,'\n\n'.join(ev[1] for _,ev in events))
        except (RuntimeError,OSError,ValueError): pass
        else:
            for k,ev in events:
                if k=='billing': state[k]=ev[0]
                else: state[k]['alerted']=ev[0]
    # Preserve counters across restart; do not write when disabled.
    if json.dumps(state,sort_keys=True)!=previous: write_private(p,state)
    return True
def probe(target):
    # TCP-only: does not bypass mTLS or claim the VPN tunnel is healthy.
    try:
        with socket.create_connection((str(ipaddress.ip_address(target)),443),timeout=5): return True
    except (OSError,ValueError): return False
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=('configure','configure-external','test','check-external'))
    parser.add_argument('--state',type=Path,default=Path('/var/lib/obhodus-manager'))
    args=parser.parse_args()
    try:
        if args.mode.startswith('configure'): configure(args.state,args.mode=='configure-external')
        else:
            c=load_config(args.state)
            if not c: raise ValueError('Telegram is not configured')
            if args.mode=='test': send(c,'Обходус · тестовое уведомление')
            elif c.get('target'): tick(args.state,healthy=probe(c['target']),external=True)
            else: raise ValueError('External monitor is not configured')
    except (ValueError,RuntimeError,OSError,KeyError,TypeError): raise SystemExit('Operation failed; check configuration and Telegram connectivity')
if __name__=='__main__': main()
