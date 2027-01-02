const {chromium}=require(process.env.RUNNER_TEMP+"/island-playwright/node_modules/playwright");
const cp=require("child_process"),fs=require("fs"),path=require("path"),assert=require("assert");
const {E,APP,PID,probe,keyboard,RUNNER_TEMP}=process.env;
const ext=path.join(APP,"Contents/Resources/ChromeExtension"),profile=path.join(RUNNER_TEMP,"iflow-chrome-profile");
const delay=ms=>new Promise(r=>setTimeout(r,ms));
function k(name){cp.execFileSync(keyboard,[name])}
function shot(name){cp.execFileSync("screencapture",["-x",path.join(E,name+".png")])}
const viewport=cp.execFileSync(probe,["permissions"],{encoding:"utf8"}).match(/screen_points=\([^,]+,[^,]+, ([\d.]+),/);
const center=viewport ? Number(viewport[1])/2 : 512;
function rect(){const r=cp.execFileSync(probe,["window",PID],{encoding:"utf8"}).trim().split("\n").map(v=>v.split(" ").map(Number));return r.find(a=>a.length===4&&Math.abs(a[0]+a[2]/2-center)<8&&a[1]>=25)}
async function waitFor(fn,timeout=15000){const t=Date.now();while(Date.now()-t<timeout){if(await fn())return;await delay(200)}throw Error("Timed out expected UI")}
function wav(){const samples=16000,b=Buffer.alloc(44+samples*2);b.write("RIFF",0);b.writeUInt32LE(b.length-8,4);b.write("WAVEfmt ",8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(8000,24);b.writeUInt32LE(16000,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write("data",36);b.writeUInt32LE(samples*2,40);return b.toString("base64")}
const pageHTML='<!doctype html><meta charset="utf-8"><button id="go">Play synthetic audio</button><audio id="a" loop src="data:audio/wav;base64,'+wav()+'"></audio><script>navigator.mediaSession.metadata=new MediaMetadata({title:"Synthetic Yandex track",artist:"GUI test"});go.onclick=async()=>{await a.play();navigator.mediaSession.playbackState="playing"};</script>';
(async()=>{
 const context=await chromium.launchPersistentContext(profile,{channel:"chromium",headless:false,ignoreDefaultArgs:["--disable-extensions"],args:["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost","--lang=en-US"]});
 try {
  const page=context.pages()[0]||await context.newPage();await page.goto("chrome://extensions");await page.bringToFront();
  // User's actual browser UI, no --load-extension argument.
  const dev=page.locator("#devMode");await dev.waitFor({state:"visible"});await dev.click();await delay(300);
  await page.screenshot({path:path.join(E,"chrome-extension-controls.png")});shot("chrome-extension-controls-screen");
  const load=page.getByRole("button",{name:"Load unpacked"});await load.waitFor({state:"visible"});await load.click();
  await delay(700);shot("chrome-file-picker");
  // Native file picker path exactly as copied from app GUI.
  k("goto");await delay(400);k("paste");await delay(400);shot("chrome-go-folder");
  k("return");await delay(600);k("return");await delay(800);shot("chrome-after-load");
  await waitFor(async()=>context.serviceWorkers().some(w=>w.url().includes("amdcpdjaeefeanbfhldhmngcadeijgne")),20000);
  console.log("PASS: real Chrome UI Developer mode/Load unpacked, native file chooser and copied path installed extension");
  await page.screenshot({path:path.join(E,"chrome-extension-installed.png")});
  await context.route("https://music.yandex.ru/**",r=>r.fulfill({status:200,contentType:"text/html",body:pageHTML}));
  const mock=await context.newPage();await mock.goto("https://music.yandex.ru/mock");await mock.click("#go");await waitFor(()=>{let r=rect();return r&&r[3]<80},20000);
  console.log("PASS: GUI-installed extension shows actual mock track in Island Flow");await mock.close();
  await page.bringToFront();await page.reload();await delay(500);
  if(process.env.ISLAND_UPGRADE==="1"){
    assert.equal(process.env.RUNNER_ENVIRONMENT,"github-hosted");
    assert.equal(APP,path.join(RUNNER_TEMP,"iflow-install/Applications/IslandFlow.app"));
    const command=(...args)=>cp.execFileSync(args.shift(),args,{encoding:"utf8"}).trim();
    const bridge=fs.readFileSync(process.env.MANIFEST,"utf8");
    const extension=JSON.parse(fs.readFileSync(path.join(ext,"manifest.json")));
    assert.equal(extension.version,"0.2.0");
    let running=PID;
    for(const [name,v,adapter] of [["New","0.3.6","0.3.0"],["Old","0.3.5","0.2.0"]]){
      command("kill",running);await delay(1000);
      assert(!fs.existsSync("/tmp/islandflow-chrome-"+process.getuid()+"/media.sock")||!cp.spawnSync("pgrep",["-x","IslandFlow"]).stdout.length);
      fs.rmSync(APP,{recursive:true});command("ditto",path.join(RUNNER_TEMP,name+"IslandFlow.app"),APP);
      command("codesign","--verify","--strict",APP);
      assert.equal(command("/usr/libexec/PlistBuddy","-c","Print CFBundleShortVersionString",path.join(APP,"Contents/Info.plist")),v);
      command("open","-n",APP);await delay(1350);
      running=command("pgrep","-x","IslandFlow");
      assert(/^\d+$/.test(running));
      assert.equal(command(probe,"window",running),"","stale session on cold launch");
      assert.equal(fs.readFileSync(process.env.MANIFEST,"utf8"),bridge);
      const manifest=JSON.parse(fs.readFileSync(path.join(ext,"manifest.json")));
      assert.equal(manifest.key,extension.key);
      assert.equal(manifest.version,adapter);
      await page.bringToFront();await page.reload();await delay(600);
      const updated=page.locator("extensions-item").filter({hasText:"Island Flow — Яндекс Музыка"});
      await updated.waitFor({state:"visible"});
      const reload=updated.getByRole("button",{name:"Reload",exact:true});
      if(await reload.count())await reload.click();else await updated.locator("#dev-reload-button").click();
      await delay(800);shot("reload-"+v);
      const next=await context.newPage();await next.goto("https://music.yandex.ru/mock");await next.click("#go");
      await waitFor(()=>command(probe,"window",running).split(" ").at(-1)==="36.0",25000);
      const worker=context.serviceWorkers().find(w=>w.url().includes("amdcpdjaeefeanbfhldhmngcadeijgne"));
      assert(worker);assert.equal(await worker.evaluate(()=>chrome.runtime.getManifest().version),adapter);
      console.log("PASS installed",v,"same registry and ID, no stale track, Chrome reload",adapter,"received playing synthetic track");
      await next.close();await delay(850);
      assert.equal(command(probe,"window",running),"");
    }
    command("kill",running);await delay(500);
    await page.bringToFront();await page.reload();await delay(550);
  }
  // Remove only test extension from the actual chrome://extensions UI.
  const item=page.locator("extensions-item").filter({hasText:"Island Flow — Яндекс Музыка"});await item.waitFor({state:"visible"});await item.getByRole("button",{name:"Remove"}).click();await delay(400);
  shot("chrome-remove-confirm");
  const dlg=page.getByRole("dialog");
  if(await dlg.count()===1)await dlg.getByRole("button",{name:"Remove",exact:true}).click();
  else {try{console.log(cp.execFileSync(probe,["front-dialog","Remove"],{encoding:"utf8"}))}catch(e){console.log("Native confirmation AX failed",String(e.stdout||""));k("return");await delay(300)}}
  shot("chrome-after-remove");
  await waitFor(async()=>!(await item.count()),10000);console.log("PASS: extension removed through actual Chrome UI");
 } finally {await context.close()}
})().catch(err=>{console.error(err);process.exit(1)});
