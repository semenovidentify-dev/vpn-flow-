"""Pure public candidate policy: no private credentials, no network side effects."""
import re
APP_BASE="1a1bea9314252f3f200851561076be3ce4f80ad6"
INITIAL_ANDROID="v3.1.20260814"
INITIAL_ANDROID_SHA="5c16489e2cd9ed3a0a7a27c7445bba5238132f86"
AUTO_MIN=105000
AUTO_MAX=109999
def tagkey(s):
 assert re.fullmatch(r'v[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,9}',s),s
 return tuple(map(int,s[1:].split('.')))
def versionkey(s):
 assert re.fullmatch(r'1\.1\.[0-9]{1,6}',s),s
 return tuple(map(int,s.split('.')))
def sha(s):assert re.fullmatch(r'[0-9a-f]{40}',s);return s
def valid_pins(p):
 a=p['android'];g=p['go']
 assert a['repository']=='amnezia-vpn/amneziawg-android' and g['repository']=='amnezia-vpn/amneziawg-go' and g['module']=='github.com/amnezia-vpn/amneziawg-go/v3'
 tagkey(a['tag']);sha(a['commit']);tagkey(g['tag']);sha(g['commit'])
 assert re.fullmatch(r'h1:[A-Za-z0-9+/]{43}=',g['sum'])
def plan(ledger,official,commit,dry,run_id):
 assert ledger['schema']==1 and ledger['app_source']==APP_BASE
 assert official['draft'] is False and official['prerelease'] is False
 current=ledger['verified'];valid_pins(current['pins'])
 versionkey(current['version']);assert 101037<=current['version_code']<=AUTO_MAX
 tag=official['tag_name'];new=tagkey(tag);old=tagkey(current['pins']['android']['tag']);sha(commit)
 if new==old:
  assert commit==current['pins']['android']['commit'],'Official existing tag moved; manual review required'
  return {'build':False,'reason':'unchanged official release'}
 if new<old:return {'build':False,'reason':'official rollback refused'}
 attempted=ledger.get('attempt')
 if attempted:
  prior=tagkey(attempted['awg_tag']);sha(attempted['android_commit']);versionkey(attempted['version'])
  if new==prior:
   assert commit==attempted['android_commit'],'Previously attempted official tag moved; review required'
   return {'build':False,'reason':'same official release already attempted; no duplicate compilation','attempt_run':attempted['run_id']}
  if new<prior:return {'build':False,'reason':'official rollback behind attempted tag refused'}
 if dry:return {'build':False,'reason':'new official release; dry-run, no compilation'}
 code=max(AUTO_MIN,current['version_code']+1,(attempted['version_code']+1 if attempted else AUTO_MIN))
 patch=max(versionkey(current['version'])[-1]+1,(versionkey(attempted['version'])[-1]+1 if attempted else 5),int(ledger.get('reserved_manual_patch',10))+1)
 assert code<=AUTO_MAX and patch<=999999
 attempt={'awg_tag':tag,'android_commit':commit,'version':f'1.1.{patch}','version_code':code,'run_id':int(run_id)}
 return {'build':True,'reason':'new official compatible-build attempt reserved','attempt':attempt}
