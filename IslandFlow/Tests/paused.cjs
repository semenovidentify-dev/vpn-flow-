const fs=require("fs"),vm=require("vm"),assert=require("node:assert/strict");
let receive,ts=100000,remove,native,commands=[];
const fake={runtime:{id:"test",onMessage:{addListener:f=>receive=f},connectNative:()=>({
 onDisconnect:{addListener:()=>{}},onMessage:{addListener:f=>native=f},postMessage:v=>{},disconnect:()=>{}})},
 tabs:{onRemoved:{addListener:f=>remove=f},onUpdated:{addListener:()=>{}},sendMessage:(tab,m,options)=>{commands.push([tab,m,options]);return Promise.resolve()}}};
const env=vm.createContext({chrome:fake,URL,Date:{now:()=>ts},TextEncoder,crypto:require("node:crypto").webcrypto});
vm.runInContext(fs.readFileSync(process.argv[2]||"ChromeExtension/worker.js","utf8"),env);
function send(id,playing){
  ts+=300;
  receive({type:"state",title:"Track "+id,artist:"CI",canToggle:true,playing},{id:"test",tab:{id},documentId:"doc"+id,url:"https://music.yandex.ru/album",frameId:0});
}
send(10,true);send(11,false);send(10,false);
let targets=[];
for(let i=0;i<8;i++){send(11-i%2,false);targets.push(vm.runInContext("active",env))}
console.log("active tabs after 8 paused heartbeats:",targets);
assert(targets.every(x=>x===10),"unrelated paused tabs captured focus");
send(11,true);assert.equal(vm.runInContext("active",env),11);
remove(11);assert.equal(vm.runInContext("active",env),10);
console.log("PASS paused tab stable, playing tab takes over, close restores prior tab")
