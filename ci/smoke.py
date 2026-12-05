import json, pathlib, re, subprocess, sys, tempfile, time, urllib.request, urllib.error
app=pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='sales-flow-ci-') as tmp:
    data=pathlib.Path(tmp)
    subprocess.run(['/usr/bin/open','-n','-a',str(app),'--args','--no-browser','--data-dir='+tmp],check=True)
    marker=data/'v3-url'
    key=None
    try:
        for _ in range(100):
            if marker.is_file(): break
            time.sleep(.2)
        else: raise RuntimeError('App did not start through LaunchServices')
        url=marker.read_text().strip()
        assert re.fullmatch(r'http://127\.0\.0\.1:\d+/',url)
        page=urllib.request.urlopen(url,timeout=5).read().decode()
        assert 'Sales Flow' in page
        key=re.search(r"const key='([0-9a-f]{64})'",page).group(1)
        def post(path, payload=None):
            req=urllib.request.Request(url+path,data=json.dumps(payload or {}).encode(),headers={'Content-Type':'application/json','X-Flow-Key':key},method='POST')
            with urllib.request.urlopen(req,timeout=10) as r: return json.load(r)
        def get(path):
            req=urllib.request.Request(url+path,headers={'X-Flow-Key':key})
            with urllib.request.urlopen(req,timeout=5) as r: return json.load(r)
        before=get('api/leads?mode=live')
        second_process=subprocess.Popen([str(app/'Contents/MacOS/SalesFlow'),'--no-browser','--data-dir='+tmp],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        assert second_process.wait(timeout=5)==0
        assert marker.read_text().strip()==url and get('api/leads?mode=live')==before
        print('Native single-instance lock: OK')
        first=post('api/demo')
        second=post('api/demo')
        assert first['accepted']==1 and first['review']==1 and first['filtered']==2 and first['duplicates']==1,first
        assert second['accepted']==second['review']==second['filtered']==0 and second['duplicates']==5,second
        print('LaunchServices, dashboard and deduplication: OK',first,second)
        def status(path,payload,expected):
            try: post(path,payload)
            except urllib.error.HTTPError as e: assert e.code==expected,(path,e.code)
            else: raise AssertionError((path,'expected HTTP error',expected))
        assert post('api/providers',{'id':'shikari','enabled':False})['enabled']['shikari'] is False
        status('api/shikari',{'token':'fake'},409)
        assert post('api/providers',{'id':'shikari','enabled':True})['enabled']['shikari'] is True
        lead={'provider':'telegram','message':'Нужен дизайнер сайта на Tilda','link':'https://t.me/example/123'}
        assert post('api/manual-lead',lead)['accepted']==1
        lead['provider']='lidopad'
        assert post('api/manual-lead',lead)['duplicates']==1
        status('api/manual-lead',{'provider':'orunt','message':'Нужен дизайнер','link':'https://kwork.ru/project/1','direct_confirmed':True},400)
        status('api/telegram-notify',{'test':True},400)
        print('Packaged app provider switching, cross-provider import, marketplace rejection, notification approval: OK')
        assert post('api/profile',{'username':'@Restart_Test'})['username']=='@Restart_Test'
        old_url=url
        post('api/stop')
        for _ in range(100):
            if not marker.exists(): break
            time.sleep(.1)
        else: raise RuntimeError('app did not stop')
        subprocess.run(['/usr/bin/open','-n','-a',str(app),'--args','--no-browser','--data-dir='+tmp],check=True)
        for _ in range(100):
            if marker.is_file(): break
            time.sleep(.2)
        else: raise RuntimeError('app did not restart')
        url=marker.read_text().strip()
        page=urllib.request.urlopen(url,timeout=5).read().decode()
        key=re.search(r"const key='([0-9a-f]{64})'",page).group(1)
        assert get('api/profile')['username']=='@Restart_Test'
        assert get('api/leads?mode=live')['total']==1
        assert post('api/demo')['duplicates']==5
        print('Native restart: profile, leads and duplicate state retained; old port',old_url,'new port',url)
    finally:
        if key:
            try: post('api/stop')
            except Exception: pass
        else: subprocess.run(['/usr/bin/pkill','-x','SalesFlow'],check=False)
