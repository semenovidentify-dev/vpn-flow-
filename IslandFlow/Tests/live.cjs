// No route overrides, no login, no profile import. No sensitive responses or URLs in logs.
const {chromium}=require(process.env.RUNNER_TEMP+"/island-playwright/node_modules/playwright");
const cp=require("child_process"),path=require("path"),assert=require("assert");
const {E,APP,PID,probe,RUNNER_TEMP}=process.env;
const ext=path.join(APP,"Contents/Resources/ChromeExtension");
(async()=>{
 const context=await chromium.launchPersistentContext(path.join(RUNNER_TEMP,"iflow-chrome-profile"),{channel:"chromium",headless:false,ignoreDefaultArgs:["--disable-extensions"],args:["--window-size=980,650","--disable-extensions-except="+ext,"--load-extension="+ext]});
 try{
  const p=await context.newPage();
  const response=await p.goto("https://music.yandex.ru/",{waitUntil:"domcontentloaded",timeout:35000});
  await p.waitForTimeout(5000);
  const allow=["https://music.yandex.ru","https://music.yandex.com"].includes(new URL(p.url()).origin);
  console.log("Public service. HTTP",response?.status(),"permitted origin",allow);
  if(!allow){console.log("OUTSIDE supported origins, no action");return}
  const txt=await p.locator("body").innerText({timeout:5000});
  console.log("Page title:",(await p.title()).slice(0,100),"visible intro:",txt.slice(0,230));
  await p.screenshot({path:path.join(E,"public.png")});
  if(/не доступ|недоступ|not available|not yet available|captcha|робот|вашей стране|ограничен/i.test(txt)){
   console.log("BLOCKED public access; no retries, no login");return
  }
  const play=p.getByRole("button",{name:/^Слушать$|^Воспроизвести$|^Play$|^Слушать мою волну$/i}).first();
  if(!await play.isVisible()){console.log("No public Play button. No live playback verified");return}
  await play.click({timeout:4000});await p.waitForTimeout(5000);
  const worker=context.serviceWorkers().find(w=>w.url().includes("amdcpdjaeefeanbfhldhmngcadeijgne"));
  const state=worker && await worker.evaluate(()=>{const s=current();return [!!s.title,s.playing,s.canToggle,s.canNext,s.canPrevious,!!s.art,ready]});
  console.log("Public site title, playing, toggle, next, prev, art, ready",state);
  const frame=cp.execFileSync(probe,["window",PID],{encoding:"utf8"});console.log("Panel",frame);
  if(!state?.[1]||!frame)console.log("No confirmed public playback. Stop.");
  else cp.execFileSync("screencapture",["-x",path.join(E,"public-playing.png")]);
 }catch(e){console.log("Public check inconclusive:",String(e).split("\n")[0].slice(0,150))}
 finally{await context.close()}
})().catch(err=>{console.error(err.message);process.exit(1)});

