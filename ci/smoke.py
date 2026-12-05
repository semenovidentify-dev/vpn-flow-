import json, pathlib, re, subprocess, sys, tempfile, time, urllib.request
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
        def post(path):
            req=urllib.request.Request(url+path,data=b'{}',headers={'Content-Type':'application/json','X-Flow-Key':key},method='POST')
            with urllib.request.urlopen(req,timeout=10) as r: return json.load(r)
        first=post('api/demo')
        second=post('api/demo')
        assert first['accepted']==1 and first['review']==1 and first['filtered']==2 and first['duplicates']==1,first
        assert second['accepted']==second['review']==second['filtered']==0 and second['duplicates']==5,second
        print('LaunchServices, dashboard and deduplication: OK',first,second)
    finally:
        if key:
            try: post('api/stop')
            except Exception: pass
        else: subprocess.run(['/usr/bin/pkill','-x','SalesFlow'],check=False)
