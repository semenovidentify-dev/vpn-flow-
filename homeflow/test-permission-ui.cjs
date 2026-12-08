'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(process.env.HOMEFLOW_TEST_UI||'index.html','utf8');
const section=(a,b)=>{const i=html.indexOf(a),j=html.indexOf(b,i);assert(i>=0&&j>i,a);return html.slice(i,j);};
const context=vm.createContext({setTimeout,clearTimeout,AbortController,performance,navigator:{},LOCAL_TOKEN:'a'.repeat(64),window:{location:{reload(){throw Error('unexpected reload')}}}});
const run=code=>vm.runInContext(code,context);
run(section('function hfAXProbeConfirmed','let permissionRefreshGeneration=0;'));
run(section('function hfRestartIdentity',"$('permissionsRestart').onclick"));
const identity={ok:true,appkit_ready:true,host_protocol:'24.1',bundle_id:'media.semenov.homeflow',running_bundle_id:'media.semenov.homeflow',pid:42,build_id:'24.1-audit.6',path:'/Users/test/Applications/Home Flow.app',bundle_path:'/Users/test/Applications/Home Flow.app'};
const code={ok:true,self_status:0,dynamic_validity:0,disk_validity:0,static_identity_matches_disk:true,self_static:{identifier:identity.bundle_id,cdhash:'b'.repeat(40)},disk:{cdhash:'b'.repeat(40)}};
context.identity=identity;context.code=code;
(async()=>{
 assert.equal(run("hfAXProbeConfirmed({ok:true,status:'pass',attempted:true,trust_before:true,trust_after:true,ax_code:0})"),true);
 for(const patch of [{trust_after:false},{attempted:false},{ax_code:-25211},{status:'blocked'},{ok:'true'}]){
  context.probe={ok:true,status:'pass',attempted:true,trust_before:true,trust_after:true,ax_code:0,...patch};
  assert.equal(run('hfAXProbeConfirmed(probe)'),false);
 }
 assert.match(run("hfPermissionDiagnosticText({ax:'granted',screen:'granted'},null,'granted')"),/реальный запрос Finder не подтверждён.*\n.*снимок не проверялся.*\n.*аудиосигнал не проверялся/);
 assert.equal(await run('hfMicPermissionState()'),'unchecked');
 context.navigator.permissions={query:async()=>({state:'prompt'})};
 assert.equal(await run('hfMicPermissionState()'),'prompt');
 context.navigator.permissions={query:async()=>{throw Error('unsupported')}};
 assert.equal(await run('hfMicPermissionState()'),'unchecked');
 assert.equal(await run("hfBoundedPermissionRead(()=>new Promise(()=>{}),'timeout',10)"),'timeout');
 const before=run('hfRestartIdentity(identity,code)');assert(before);context.before=before;
 for(const patch of [{pid:42},{pid:43,build_id:'other'},{pid:43,appkit_ready:false},{pid:43,bundle_id:'other'}]){
  context.next={...identity,...patch};assert.equal(run('hfRestartMatches(before,hfRestartIdentity(next,code))'),false);
 }
 context.next={...identity,pid:43};
 assert.equal(run('hfRestartMatches(before,hfRestartIdentity(next,code))'),true);
 context.badCode={...code,static_identity_matches_disk:false};
 assert.equal(run('hfRestartIdentity(next,badCode)'),null);
 const response=(data,status=200)=>({ok:status===200,status,json:async()=>data,text:async()=>String(data)});
 let calls=[];
 context.fetch=async(path,opts)=>{calls.push(path);return response('',403);};
 assert.equal(await run('hfRestartPoll(before)'),false);
 assert.deepEqual(calls,['/permission_state','/']);
 const token='c'.repeat(64);
 calls=[];
 context.fetch=async(path,opts)=>{
  calls.push(path);
  if(path==='/permission_state')return response('',403);
  if(path==='/')return response('const LOCAL_TOKEN="'+token+'";');
  assert.equal(opts.headers['X-Home-Flow'],token);
  return response(path==='/lab_identity'?context.next:code);
 };
 assert.equal(await run('hfRestartPoll(before)'),true);
 assert.deepEqual(calls,['/permission_state','/','/lab_identity','/lab_code_identity']);
 context.next={...identity,pid:43,build_id:'old build'};
 assert.equal(await run('hfRestartPoll(before)'),false);
 console.log('PASS permission UI: actual AX evidence, no microphone prompt, bounded read, exact restart PID/build/path/signature, unrelated 403 refusal');
})().catch(e=>{console.error(e);process.exitCode=1;});
