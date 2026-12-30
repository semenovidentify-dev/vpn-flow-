import copy,json
from pathlib import Path
from watch_policy import plan,APP_BASE
p=Path(__file__).parent
pins=json.loads((p/'ledger.seed.json').read_text())['verified']['pins']
ledger={'schema':1,'app_source':APP_BASE,'verified':{'version':'1.1.10','version_code':101037,'pins':pins},'attempt':None}
def rel(tag):return {'tag_name':tag,'draft':False,'prerelease':False}
old=pins['android']['tag'];sha=pins['android']['commit'];future='v3.1.20260815';nextsha='a'*40
assert not plan(ledger,rel(old),sha,False,1)['build']
assert not plan(ledger,rel('v3.1.20260813'),'b'*40,False,1)['build']
assert not plan(ledger,rel(future),nextsha,True,1)['build']
a=plan(ledger,rel(future),nextsha,False,1)['attempt']
assert a['version']=='1.1.11' and a['version_code']==105000
ledger['attempt']=a
assert not plan(ledger,rel(future),nextsha,False,2)['build']
b=plan(ledger,rel('v3.1.20260816'),'c'*40,False,3)['attempt']
assert b['version']=='1.1.12' and b['version_code']==105001
for tag,hashx in [(old,'c'*40),(future,'c'*40)]:
 try:plan(ledger,rel(tag),hashx,False,2)
 except AssertionError:pass
 else:raise AssertionError('moved tag accepted')
for k in ('draft','prerelease'):
 r=rel(future);r[k]=True
 try:plan(ledger,r,nextsha,False,2)
 except AssertionError:pass
 else:raise AssertionError('nonstable release accepted')
print('AUTO114_UNCHANGED_DRY_RUN_FUTURE_RESERVE_DEDUP_ROLLBACK_MOVED_TAG_PASS')
