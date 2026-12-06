const fs=require('node:fs'),assert=require('node:assert/strict');
const {chromium}=require('playwright-core');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN,headless:true,args:['--no-sandbox']});
 try{
  const page=await browser.newPage({viewport:{width:390,height:844},colorScheme:'light'});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  let ax='denied',screen='denied',opened=[],checks=[];
  const html=fs.readFileSync(__dirname+'/index.html','utf8').replace('"__LOCAL_KEY__"','""').replace('"__LOCAL_TOKEN__"','"local-test"');
  await page.route('http://127.0.0.1:8766/**',async route=>{
   const req=route.request(),path=new URL(req.url()).pathname;
   if(path==='/')return route.fulfill({contentType:'text/html',body:html});
   let body={ok:true};const args=req.postDataJSON()||{};
   if(path==='/permission_state')body={ok:true,ax,screen};
   if(path==='/lab_identity')body={ok:true,version:'22',architecture:'arm64',pid:42,path:'/Applications/Home Flow.app',signature:'Host 22.1'};
   if(path==='/permissions_verify'){checks.push(args.kind);body={ok:true,status:args.kind==='accessibility'&&ax!=='granted'||args.kind==='screen'&&screen!=='granted'?'pending':'granted',message:'Проверено'};}
   if(path==='/permissions_step'){opened.push(args.kind);body={ok:true,status:'requested',message:'Открой настройки'};}
   if(path==='/downloads_current')body={ok:true,id:'test',moves:[{name:'Home Flow 21.zip',destination:'Home Flow'},{name:'report.pdf',destination:'Документы'}]};
   if(path==='/screen_proposal')body={ok:true,app:'ChatGPT',window:'Conversation',label:'Read aloud'};
   if(path==='/tool'&&args.name==='scenario')body={ok:true,scenarios:[{name:'Работа',trigger:'',steps:[]}]};
   if(path==='/tool'&&args.name==='profile_get')body={ok:true,profile:{name:'Максим',style:'Кратко'}};
   return route.fulfill({contentType:'application/json',body:JSON.stringify(body)});
  });
  await page.goto('http://127.0.0.1:8766/');
  await page.locator('#permissionPanel').waitFor({state:'visible'});assert.equal(await page.locator('#permissionPanel').evaluate(el=>el.compareDocumentPosition(document.querySelector('.voice'))&Node.DOCUMENT_POSITION_FOLLOWING),4);
  assert.equal(await page.locator('#screenTools').isVisible(),false);
  assert.equal(await page.locator('#desktopTools').isVisible(),false);
  assert.equal(await page.locator('#model').isVisible(),false);
  assert.equal(await page.locator('#downloadsDate').isVisible(),false);
  assert.equal(await page.locator('#scenarioName').isVisible(),false);
  const overflow=()=>page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth);
  assert.equal(await overflow(),false);
  await page.screenshot({path:'homeflow-main.png'});
  await page.locator('#permissionsCheck').click();
  await page.locator('#permissionsNext').waitFor({state:'visible'});
  assert.deepEqual(opened,['accessibility']);
  await page.locator('#permissionsNext').click();
  await page.waitForFunction(()=>!document.getElementById('permissionsNext').disabled);
  assert.deepEqual(opened,['accessibility']);assert.equal(checks.at(-1),'accessibility');assert.equal(await page.locator('#permissionsRestart').isVisible(),true);
  ax='granted';
  await page.locator('#permissionsNext').click();
  await page.waitForFunction(()=>document.getElementById('permissionStep').textContent.includes('Запись экрана')&&!document.getElementById('permissionsNext').disabled);
  assert.deepEqual(opened,['accessibility','screen']);
  screen='granted';
  await page.locator('#permissionsNext').click();
  await page.locator('#permissionPanel').waitFor({state:'hidden'});
  await page.locator('#accessNotice').waitFor({state:'hidden'});
  await page.locator('#settingsToggle').click();
  await page.evaluate(()=>loadDownloadsPlan('test'));
  await page.locator('#downloadsApply').waitFor({state:'visible'});
  assert.equal(await page.locator('#downloadsProject').isVisible(),false);
  assert((await page.locator('#downloadsPlan').textContent()).includes('Home Flow 21.zip'));
  await page.screenshot({path:'homeflow-downloads.png'});
  await page.locator('#downloadsCancel').click();assert.equal(await page.locator('#desktopTools').isVisible(),false);
  await page.evaluate(()=>loadScreenPreview('prepare_press','test'));
  assert.equal(await page.locator('#screenPress').isVisible(),true);assert.equal(await page.locator('#screenSend').isVisible(),false);
  await page.locator('#screenDiscard').click();assert.equal(await page.locator('#screenTools').isVisible(),false);
  await page.locator('#scenarioPanel summary').click();await page.waitForFunction(()=>document.querySelector('#scenarioList option[value="Работа"]'));
  assert.equal(await page.locator('#scenarioName').isVisible(),false);
  await page.locator('#scenarioPanel summary').click();
  await page.setViewportSize({width:320,height:800});assert.equal(await overflow(),false);
  await page.setViewportSize({width:1000,height:900});await page.emulateMedia({colorScheme:'dark'});assert.equal(await overflow(),false);
  await page.screenshot({path:'homeflow-dark.png'});
  assert.deepEqual(errors,[]);
  console.log('PASS: real Chromium layout, hidden technical fields, permission recheck, voice confirmation cards, scenario list and no horizontal overflow');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
