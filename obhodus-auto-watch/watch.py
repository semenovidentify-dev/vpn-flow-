from pathlib import Path
import base64,json,os,subprocess
from watch_policy import plan,APP_BASE
REPO='semenovidentify-dev/vpn-flow-';BRANCH='audit/obhodus-1x-auto-ledger';PATH='obhodus-auto-watch/ledger.json'
def gh(*args):return json.loads(subprocess.check_output(['gh','api',*args],text=True))
def context():
 file=gh(f'repos/{REPO}/contents/{PATH}?ref={BRANCH}')
 return file,json.loads(base64.b64decode(file['content']))
def main():
 assert os.environ['GITHUB_REPOSITORY']==REPO and os.environ['GITHUB_REF']=='refs/heads/main'
 file,ledger=context()
 rel=gh('repos/amnezia-vpn/amneziawg-android/releases/latest')
 from watch_policy import tagkey,sha
 tag=rel['tag_name'];tagkey(tag)
 raw=subprocess.check_output(['git','ls-remote','--tags','https://github.com/amnezia-vpn/amneziawg-android.git','refs/tags/'+tag,'refs/tags/'+tag+'^{}'],text=True)
 rows=dict(line.split('\t')[::-1] for line in raw.splitlines())
 commit=rows.get('refs/tags/'+tag+'^{}') or rows.get('refs/tags/'+tag);sha(commit)
 decision=plan(ledger,rel,commit,os.environ['DRY_RUN']=='true',os.environ['GITHUB_RUN_ID'])
 outputs={'build':str(decision['build']).lower(),'tag':tag,'commit':commit,'version':'','code':''}
 if decision['build']:
  attempt=decision['attempt'];ledger['attempt']=attempt
  body={'message':'Reserve one compatible AWG build attempt '+tag,'branch':BRANCH,'sha':file['sha'],'content':base64.b64encode((json.dumps(ledger,sort_keys=True,indent=2)+'\n').encode()).decode()}
  subprocess.run(['gh','api','--method','PUT',f'repos/{REPO}/contents/{PATH}','--input','-'],input=json.dumps(body),text=True,check=True,stdout=subprocess.DEVNULL)
  outputs.update(version=attempt['version'],code=str(attempt['version_code']))
 with open(os.environ['GITHUB_OUTPUT'],'a') as f:
  for k,v in outputs.items():f.write(f'{k}={v}\n')
 print('OFFICIAL_AWG_WATCH',tag,commit,decision['reason'])
 if decision.get('attempt_run'):
  result=gh(f'repos/{REPO}/actions/runs/{decision["attempt_run"]}')
  print('PRIOR_ATTEMPT_STATUS',result['status'],result['conclusion'])
  if result['conclusion'] not in ('success',None):print('COMPATIBILITY_REVIEW_REQUIRED_NO_AUTOMATIC_RETRY')
if __name__=='__main__':main()
