import os,json,pathlib,subprocess,base64,hashlib,zipfile,io,re
from watch_policy import APP_BASE,valid_pins,tagkey,versionkey
REPO='semenovidentify-dev/vpn-flow-';BRANCH='audit/obhodus-1x-auto-ledger';PATH='obhodus-auto-watch/ledger.json'
def gh(*args):return json.loads(subprocess.check_output(['gh','api',*args],text=True))
def sha(b):return hashlib.sha256(b).hexdigest()
assert os.environ['GITHUB_REPOSITORY']==REPO and os.environ['GITHUB_REF']=='refs/heads/main'
f=gh(f'repos/{REPO}/contents/{PATH}?ref={BRANCH}');ledger=json.loads(base64.b64decode(f['content']));attempt=ledger['attempt']
assert ledger['app_source']==APP_BASE and attempt['run_id']==int(os.environ['GITHUB_RUN_ID'])
a=gh(f'repos/{REPO}/actions/artifacts/{os.environ["ARTIFACT_ID"]}')
assert a['workflow_run']['id']==attempt['run_id'] and not a['expired']
assert a['name']==f'Obhodus-{attempt["version"]}-AWG-unsigned-verified-input' and re.fullmatch(r'sha256:[0-9a-f]{64}',a['digest'])
archive=subprocess.check_output(['gh','api',f'repos/{REPO}/actions/artifacts/{a["id"]}/zip'])
assert sha(archive)==a['digest'][7:]
with zipfile.ZipFile(io.BytesIO(archive)) as z:
 names=set(z.namelist());assert len(names)==len(z.namelist()) and 'SHA256SUMS.txt' in names
 checks={}
 for line in z.read('SHA256SUMS.txt').decode().splitlines():
  digest,name=line.split('  ',1);assert re.fullmatch(r'[A-Za-z0-9._-]+',name) and name not in checks and sha(z.read(name))==digest
  checks[name]=digest
 assert set(checks)==names-{'SHA256SUMS.txt'}
 pins=json.loads(z.read('verified-pins.json'));valid_pins(pins)
 assert pins['android']['tag']==attempt['awg_tag'] and pins['android']['commit']==attempt['android_commit']
 assert tagkey(pins['android']['tag'])>tagkey(ledger['verified']['pins']['android']['tag'])
 assert tagkey(pins['go']['tag'])>=tagkey(ledger['verified']['pins']['go']['tag'])
 if pins['go']['tag']==ledger['verified']['pins']['go']['tag']:assert pins['go']==ledger['verified']['pins']['go']
 assert z.read('source-commit.txt').decode().strip()==APP_BASE and z.read('version-name.txt').decode().strip()==attempt['version'] and int(z.read('version-code.txt'))==attempt['version_code']
 assert z.read('tests.txt').decode().count("'failures': 0")==2 and z.read('tests.txt').decode().count("'errors': 0")==2
 proof=json.loads(z.read('auto-awg-proof.json'))
 assert proof['app_source']==APP_BASE and proof['apk_sha256']==checks['VPNFlow-unsigned.apk'] and proof['pins']==pins
 assert proof['native_nine_exact'] and len(proof['native_nine_exact'])==9 and proof['local_patch_exact_pre_and_post_images'] and proof['actual_installed_pin_verified']
 assert proof['all_native_arm64_16k']
 assert attempt['version_code']>ledger['verified']['version_code'] and versionkey(attempt['version'])>versionkey(ledger['verified']['version'])
 candidate={'source_commit':APP_BASE,'automation_commit':os.environ['APPROVED_AUTOMATION'],'run_id':attempt['run_id'],'artifact_id':a['id'],
  'artifact_sha256':a['digest'][7:],'apk_sha256':checks['VPNFlow-unsigned.apk'],'version':attempt['version'],'version_code':attempt['version_code'],'pins':pins,
  'source_workflow':'.github/workflows/obhodus-awg-upstream-watch.yml','extra_receipts':{k:v for k,v in checks.items() if k not in {'VPNFlow-unsigned.apk','verified-pins.json','tests.txt','build-revisions.txt','source-commit.txt','version-name.txt','version-code.txt'}}}
ledger['verified']={'version':candidate['version'],'version_code':candidate['version_code'],'pins':pins};ledger['candidate']=candidate
body={'message':'Verified compatible 1.x AWG unsigned candidate '+candidate['version'],'content':base64.b64encode((json.dumps(ledger,sort_keys=True,indent=2)+'\n').encode()).decode(),'branch':BRANCH,'sha':f['sha']}
subprocess.run(['gh','api','--method','PUT',f'repos/{REPO}/contents/{PATH}','--input','-'],input=json.dumps(body),text=True,check=True,stdout=subprocess.DEVNULL)
print('AUTO114_VERIFIED_UNSIGNED_CANDIDATE_LEDGER_ADVANCED')
