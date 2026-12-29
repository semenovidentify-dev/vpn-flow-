"""Offline upgrade of a stopped instance. No network or account operations."""
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import time
import uuid
from contextlib import closing

def check_plain(path):
    if path.is_symlink() or path.is_junction():
        raise ValueError('unexpected link')
    if path.exists() and not (path.is_dir() or path.is_file()):
        raise ValueError('unexpected object')


def object_file(path):
    check_plain(path)
    if not path.exists():
        return {}
    data=json.loads(path.read_text(encoding='utf-8-sig'))
    if type(data) is not dict:
        raise ValueError('invalid state')
    return data


def check_state(home):
    # Fail closed instead of silently renaming malformed configuration and
    # enrolling a different owner over the old database.
    check_plain(home)
    if not home.is_dir():
        raise ValueError('missing state directory')
    for child in home.iterdir():
        check_plain(child)
    cfg=object_file(home/'settings.json')
    vault=object_file(home/'secrets.json')
    uid=cfg.get('owner_user_id',0)
    if type(uid) is not int or uid<0 or type(cfg.get('running',False)) is not bool:
        raise ValueError('invalid owner or run state')
    group=cfg.get('bot_chat_id',0)
    if type(group) is not int or group>0 or not isinstance(cfg.get('sources',[]),list):
        raise ValueError('invalid group or source list')
    seen=set()
    for entry in cfg.get('sources',[]):
        if (not isinstance(entry,dict) or not isinstance(entry.get('id'),str)
            or not entry['id'] or entry['id'] in seen or type(entry.get('chat_id')) is not int
            or entry['chat_id']>=0 or entry['chat_id']==group
            or type(entry.get('enabled',True)) is not bool):
            raise ValueError('invalid source')
        seen.add(entry['id'])
    if any(not isinstance(vault.get(k,''),str) for k in ('bot','pair')):
        raise ValueError('invalid credential store')
    if not uid and (group or vault.get('bot') or (home/'settings.broken').exists()):
        raise ValueError('owner configuration missing')
    if not uid and (home/'server.db').exists():
        with closing(sqlite3.connect((home/'server.db').resolve().as_uri()+'?mode=ro',uri=True)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='leads'").fetchone():
                if db.execute('SELECT 1 FROM leads LIMIT 1').fetchone():
                    raise ValueError('owner missing for existing database')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def snapshot(root):
    # Called as administrator after stopping 0.1.10 and before the first
    # service launch. The Backups folder already has an admin/SYSTEM-only ACL.
    home=root/'State'
    parent=root/'Backups'
    for folder in (root,home,parent,root/'Control'):
        check_plain(folder)
    if not home.is_dir() or not any(home.iterdir()):
        return None
    check_state(home)
    tag='pre-0.1.11-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]
    stage=parent/(tag+'.partial')
    final=parent/tag
    stage.mkdir(exist_ok=False)
    try:
        (stage/'State').mkdir()
        (stage/'Control').mkdir()
        paths=list(home.iterdir())
        key=root/'Control'/'entry.key'
        check_plain(key)
        if key.exists():
            paths.append(key)
        for path in paths:
            check_plain(path)
            if not path.is_file():
                raise ValueError('unexpected state folder')
            if path.name.endswith('-shm'):
                continue  # volatile SQLite shared-memory index
            target=stage/path.relative_to(root)
            shutil.copyfile(path,target)
            if digest(target)!=digest(path):
                raise OSError('snapshot copy check')
        for filename in ('server.db','tickets.db','telegram.session'):
            target=stage/'State'/filename
            if target.is_file():
                # Any WAL is checkpointed only inside the verified copy.
                with closing(sqlite3.connect(target)) as db:
                    if db.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:
                        raise ValueError('damaged database')
        manifest={p.relative_to(stage).as_posix():digest(p) for p in stage.glob('*/*') if p.is_file()}
        (stage/'SHA256.json').write_text(json.dumps(manifest,sort_keys=True),encoding='utf-8')
        stage.rename(final)
        return final
    except Exception:
        shutil.rmtree(stage,ignore_errors=True)
        raise
