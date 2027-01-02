const {chromium}=require(process.env.RUNNER_TEMP+"/ax-media-playwright/node_modules/playwright");
const cp=require("child_process"),fs=require("fs"),http=require("http"),assert=require("assert");
function wav(){const samples=8000*180,b=Buffer.alloc(44+samples*2);b.write("RIFF",0);b.writeUInt32LE(b.length-8,4);b.write("WAVEfmt ",8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(8000,24);b.writeUInt32LE(16000,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write("data",36);b.writeUInt32LE(samples*2,40);return b.toString("base64")}
const probe=process.env.RUNNER_TEMP+"/ax-media-probe";
const out=process.env.RUNNER_TEMP+"/ax-media-evidence";
fs.mkdirSync(out,{recursive:true});
function scan(mode,name){try{let s=cp.execFileSync(probe,[mode],{encoding:"utf8",timeout:25000});fs.writeFileSync(out+"/"+name+".txt",s);return s}catch(e){fs.writeFileSync(out+"/"+name+".txt",String(e.stdout||e));return ""}}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
 const browser=await chromium.launch({headless:false,args:["--autoplay-policy=no-user-gesture-required"],ignoreDefaultArgs:["--mute-audio"]});
 try {
  const page=await browser.newPage();
  const audio=wav();
  await page.setContent('<button id="go">Play synthetic audio</button><audio id="audio" loop src="data:audio/wav;base64,'+audio+'"></audio><script>navigator.mediaSession.metadata=new MediaMetadata({title:"AX-MEDIA-FIXTURE-ALPHA",artist:"AX-MEDIA-FIXTURE-ARTIST"});go.onclick=async()=>{await audio.play();navigator.mediaSession.playbackState="playing";navigator.mediaSession.setPositionState({duration:180,position:30,playbackRate:1});};navigator.mediaSession.setActionHandler("play",()=>audio.play());navigator.mediaSession.setActionHandler("pause",()=>audio.pause());navigator.mediaSession.setActionHandler("nexttrack",()=>{navigator.mediaSession.metadata=new MediaMetadata({title:"AX-MEDIA-FIXTURE-BETA",artist:"AX-MEDIA-FIXTURE-ARTIST"})});</script>');
  await page.click("#go"); await sleep(3500);
  assert(await page.evaluate(()=>!audio.paused));
  console.log("PASS actual foreground Chromium audio playing / native MediaSession without extension");
  const compact=scan("scan","compact");
  const opened=scan("now","open");await sleep(700);
  let expanded=scan("scan","expanded");
  if(!expanded.includes("AX-MEDIA-FIXTURE-ALPHA")){
    scan("control","control-open");await sleep(500);
    scan("tile","tile-open");await sleep(600);
    expanded=scan("scan","expanded-alternate");
  }
  cp.spawnSync("screencapture",["-x",out+"/expanded.png"]);
  console.log("AX fixture title compact:",compact.includes("AX-MEDIA-FIXTURE-ALPHA"),"expanded:",expanded.includes("AX-MEDIA-FIXTURE-ALPHA"));
  console.log("AX fixture artist expanded:",expanded.includes("AX-MEDIA-FIXTURE-ARTIST"));
  if(!expanded.includes("AX-MEDIA-FIXTURE-ALPHA"))console.log("UNVERIFIED: actual system UI accessibility did not expose synthetic track");
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
