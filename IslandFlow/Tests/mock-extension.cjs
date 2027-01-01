const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const root=process.argv[2]||path.join(__dirname,'../ChromeExtension');const page=fs.readFileSync(path.join(root,'page.js'),'utf8'),worker=fs.readFileSync(path.join(root,'worker.js'),'utf8');
class FakeEvent{constructor(type,options={}){this.type=type;this.detail=options.detail}}
class Bus{constructor(){this.handlers={}} addEventListener(type,fn){(this.handlers[type]??=[]).push(fn)} dispatchEvent(e){for(const f of this.handlers[e.type]??[])f(e)}}
const window=new Bus(),document=new Bus();document.readyState='complete';
let audio={readyState:4,ended:false,paused:false,currentTime:8,duration:20,play:async()=>{audio.paused=false},pause:()=>{audio.paused=true}};
document.querySelectorAll=()=>[audio];let states=[];window.addEventListener('islandflow:media:0',e=>states.push(JSON.parse(e.detail)));
vm.runInNewContext(page,{window,document,location:{hostname:'music.yandex.ru',protocol:'https:'},navigator:{mediaSession:{metadata:{title:'Synthetic track',artist:'Test'},playbackState:'playing'}},CustomEvent:FakeEvent,setTimeout:()=>1,clearTimeout:()=>{},Date,JSON,Number,Boolean});
assert.equal(states.at(-1).title,'Synthetic track');assert.equal(states.at(-1).playing,true);assert.equal(states.at(-1).canToggle,true);
window.dispatchEvent(new FakeEvent('islandflow:command:0',{detail:JSON.stringify({id:"c1",action:"toggle",title:"Synthetic track",artist:"Test"})}));
assert.equal(audio.paused,true);assert.deepEqual(states.at(-1).reply,{id:'c1',ok:true});
let inbound,removed,updated,recv,posted=[],commands=[],opened=0,disconnected=0;
const chrome={runtime:{id:'local-extension',onMessage:{addListener:f=>inbound=f},connectNative:name=>{assert.equal(name,'media.semenov.islandflow.chrome');opened++;return{onDisconnect:{addListener:()=>{}},onMessage:{addListener:f=>recv=f},postMessage:v=>posted.push(JSON.parse(JSON.stringify(v))),disconnect:()=>disconnected++}}},tabs:{onRemoved:{addListener:f=>removed=f},onUpdated:{addListener:f=>updated=f},sendMessage:(tab,m,options)=>{commands.push({tab,m,options});return Promise.resolve()}}};
vm.runInNewContext(worker,{chrome,Date,JSON,Number,Boolean,URL,Map,TextEncoder,crypto:require("node:crypto").webcrypto});
const sender={id:'local-extension',frameId:0,tab:{id:5},url:'https://music.yandex.ru/mock'};
let value={type:'state',title:'Synthetic track',artist:'Test',playing:true,position:1,duration:20,canToggle:true,cookie:'secret sentinel'};
inbound(value,{...sender,url:'https://example.test/'});assert.equal(opened,0);
inbound(value,{...sender,frameId:1});assert.equal(opened,0);
inbound(value,sender);assert.equal(opened,1);assert.equal(posted[0].title,'Synthetic track');assert(!('cookie'in posted[0]));
recv({action:'next',id:'bad'});assert.equal(commands.length,0);
recv({action:"toggle",id:"c2",session:posted[0].session});assert.equal(commands[0].tab,5);assert.equal(commands[0].options.frameId,0);
inbound({...value,playing:false,reply:{id:'c2',ok:true}},sender);assert.equal(posted.at(-1).reply.id,'c2');
removed(5);assert.equal(posted.at(-1).title,'');assert.equal(disconnected,1);
const manifest=JSON.parse(fs.readFileSync(path.join(root,'manifest.json')));
assert.deepEqual(manifest.permissions,['nativeMessaging']);assert.deepEqual(manifest.host_permissions,['https://music.yandex.ru/*','https://music.yandex.com/*']);
console.log('PASS: mock MediaSession/HTMLMediaElement state+toggle, worker origin/frame allowlist, field minimization, native command routing, removal, narrow manifest');
