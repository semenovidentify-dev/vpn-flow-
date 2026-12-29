"""Windows runner only. Check an actual 0.1.10 database before/after setup."""
import hashlib
import io
from PIL import Image
import json
import os
import sqlite3
import sys
import time
from pathlib import Path
from contextlib import closing

if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('RUNNER_ENVIRONMENT')!='github-hosted':
    raise RuntimeError('Disposable runner required')
root=Path(os.environ['ProgramFiles'])/'SalesFlowPC'
state=root/'State'
case=sys.argv[1]
def fixture(size):
    buf=io.BytesIO()
    Image.new('RGB',(size,size),'steelblue').save(buf,'JPEG')
    return buf.getvalue()
raw,safe,thumb=map(fixture,(180,120,60))
work,file='c'*32,'a'*32
def check_actions(db):
    # Moving the seeded lead from search to manual in 0.1.10 fires sf_record.
    actions=db.execute('SELECT action,reason FROM sf_actions ORDER BY seq').fetchall()
    assert actions==[('search','history'),('manual','fixture')],actions

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from commercial import initial
business=initial()
business.update(rev=4,contact='@migration_test',intro='Fixture owner',skills='Fixture skills')
business['services']['web'].update(minimum=23000,confirmed=True,days='After brief',offer='Fixture offer')
if case=='seed':
    assert json.loads((state/'settings.json').read_text())['sources'][0]['id']=='fixture'
    with closing(sqlite3.connect(state/'server.db')) as db:
        db.execute("INSERT INTO sf_works VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                   (work,89,2,time.time(),'Landing','Mock','web','["tilda"]','',file,1))
        db.execute("INSERT INTO sf_files VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (file,89,work,0,'image/jpeg',len(raw),1,hashlib.sha256(raw).hexdigest(),
                    raw,safe,thumb,len(raw)+len(safe)+len(thumb),time.time()))
        db.execute("""INSERT INTO leads(dedupe_key,chat_id,msg_id,source_id,source_title,text,
            status,created_at,notified_at) VALUES('ci-history',-100001,365,'fixture','CI',
            'Sample order','notified',?,?)""",(time.time(),time.time()))
        db.execute("INSERT INTO sf_marks(lead,star,rating,version) SELECT id,1,'yes',2 FROM leads")
        db.execute("INSERT INTO progress VALUES(-100001,365)")
        db.execute("INSERT INTO kv VALUES('bot_offset','12345')")
        db.execute("INSERT INTO sf_reviews(lead,detail,state,reason,uid,fingerprint,revision,created,due,origin) SELECT id,'{}','search','fixture',0,'fake',4,0,0,'search' FROM leads")
        db.execute("INSERT INTO sf_actions(ts,lead,action,reason) SELECT 1,id,'search','history' FROM leads")
        db.execute("INSERT INTO kv VALUES('flow17',?)",(json.dumps(dict(mode='search',services=['web'],include=[],exclude=[],locations=[],remote=True,unknown=True,minimum=5000,hour=2,day=5,threshold=92,sources=[],rev=4)),))
        db.execute("UPDATE sf_reviews SET detail=?,state='manual' WHERE fingerprint='fake'",
                   (json.dumps(dict(draft='Legacy reviewed text',topic='web',pickRev=3,edited=True,owner=89,caseLinks=False,businessRev=4,
                     works=[dict(id=work,file=file,rev=2)])),))
        db.execute("INSERT INTO kv VALUES('commercial10:89',?)",(json.dumps(business),))
        check_actions(db)
        db.commit()
    with closing(sqlite3.connect(state/'telegram.session')) as db:
        db.execute('CREATE TABLE ci_fixture(number INTEGER)')
        db.execute('INSERT INTO ci_fixture VALUES(365)')
        db.commit()
    (state/'secrets.json').write_text('{"ci_fixture":"preserve"}',encoding='utf-8')
    print('Seeded unmodified 0.1.10 schema with a synthetic order, bot cursor and disconnected session fixture.')
elif case=='verify':
    latest=max((root/'Backups').glob('pre-0.1.11-*'),key=lambda p:p.stat().st_mtime_ns)
    manifest=json.loads((latest/'SHA256.json').read_text())
    for name,value in manifest.items():
        assert hashlib.sha256((latest/name).read_bytes()).hexdigest()==value
    assert 'Control/entry.key' in manifest
    for folder in (state,latest/'State'):
        assert json.loads((folder/'settings.json').read_text())['owner_user_id']==89
        assert json.loads((folder/'secrets.json').read_text())['ci_fixture']=='preserve'
        with closing(sqlite3.connect((folder/'server.db').as_uri()+'?mode=ro',uri=True)) as db:
            assert db.execute('PRAGMA integrity_check').fetchone()==('ok',)
            assert db.execute('SELECT text FROM leads').fetchall()==[('Sample order',)]
            assert db.execute('SELECT last_msg_id FROM progress').fetchall()==[(365,)]
            assert db.execute("SELECT value FROM kv WHERE key='bot_offset'").fetchone()==('12345',)
            assert db.execute('SELECT star,rating,version FROM sf_marks').fetchone()==(1,'yes',2)
            assert db.execute('SELECT state,reason FROM sf_reviews').fetchall()==[('manual','fixture')]
            legacy=json.loads(db.execute('SELECT detail FROM sf_reviews').fetchone()[0])
            assert legacy['draft']=='Legacy reviewed text' and legacy['pickRev']==3
            assert legacy['works']==[dict(id=work,file=file,rev=2)]
            assert legacy['edited'] and legacy['owner']==89 and not legacy['caseLinks'] and legacy['businessRev']==4
            assert json.loads(db.execute("SELECT value FROM kv WHERE key='commercial10:89'").fetchone()[0])==business
            check_actions(db)
            assert json.loads(db.execute("SELECT value FROM kv WHERE key='flow17'").fetchone()[0])['minimum']==5000
            assert db.execute('SELECT owner,rev,title,cover FROM sf_works').fetchall()==[(89,2,'Landing',file)]
            assert db.execute('SELECT project,original,safe,thumb FROM sf_files').fetchall()==[(work,raw,safe,thumb)]
            assert db.execute('SELECT count(*) FROM sf_journal').fetchone()==(1,)
        with closing(sqlite3.connect((folder/'telegram.session').as_uri()+'?mode=ro',uri=True)) as db:
            assert db.execute('SELECT number FROM ci_fixture').fetchall()==[(365,)]
    print('Integrity, pre-migration snapshot, owner, session fixture, settings, orders, cursors, commercial profile, edited draft, portfolio and all image bytes retained.')
else:
    raise ValueError('unknown migration action')
