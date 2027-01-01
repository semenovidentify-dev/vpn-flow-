// Public DOM/Media Session only. Reproduce stale metadata and reused-document commands.
const fs=require("fs"),vm=require("vm"),assert=require("node:assert/strict");
const dir=process.argv[2]||"ChromeExtension";
class Bus {
 constructor(){this.handlers={}}
 addEventListener(k,f){(this.handlers[k]??=[]).push(f)}
 emit(k,e={}){for(const f of this.handlers[k]||[])f(e)}
 dispatchEvent(e){this.emit(e.type,e)}
}
class Event {constructor(t,opts={}){this.type=t;Object.assign(this,opts)}}
const window=new Bus(),document=new Bus(),player={ended:false,readyState:4,paused:false,duration:121,currentTime:18,seekable:{length:1,start:()=>0,end:()=>121},play(){this.paused=false},pause(){this.paused=true}};
const navigator={mediaSession:{metadata:{title:"A",artist:"B"},playbackState:"playing"}};
let btn={title:"",getAttribute:n=>n==="aria-labelledby"?"name":null,getClientRects:()=>[1],closest:()=>false,click:()=>player.currentTime=0};
let root={querySelectorAll:()=>[btn]};
document.getElementById=()=>({textContent:"Предыдущая песня"});
document.readyState="complete";document.querySelectorAll=s=>s==="audio,video"?[player]:s.includes("PLAYERBAR")?[root]:[];
const events=[];
window.addEventListener("islandflow:media:0",e=>events.push(JSON.parse(e.detail)));
vm.runInNewContext(fs.readFileSync(dir+"/page.js","utf8"),{document,window,navigator,location:{hostname:"music.yandex.ru",protocol:"https:"},setTimeout:()=>1,clearTimeout(){},CustomEvent:Event});
const issue=(action,position)=>window.emit("islandflow:command:0",{detail:JSON.stringify({action,id:"t",position,title:"A",artist:"B"})});
const last=()=>events.at(-1);
console.log("labelled button",last().canPrevious,"seekable",last().canSeek);
player.ended=true;player.paused=true;document.emit("ended",{target:player});console.log("ended while Media Session stale",last().playing,last().title);
assert(!last().playing&&!last().title,"stale session remained after ended");
player.ended=false;player.paused=false;document.emit("play",{target:player});assert(last().canPrevious&&last().canSeek);
issue("previous");assert.equal(player.currentTime,0);assert.equal(last().reply.ok,true);
issue("seek",75);assert.equal(player.currentTime,75);assert.equal(last().reply.ok,true);
issue("seek",188);assert.equal(player.currentTime,75);
player.seekable.length=0;issue("seek",17);assert.equal(player.currentTime,75);
root.querySelectorAll=()=>[btn,{...btn}];document.emit("playing",{target:player});assert(!last().canPrevious);
window.emit("pagehide");assert(!last().title);console.log("PASS ended, labelled Previous restart, valid/invalid seek, ambiguity, page close");
