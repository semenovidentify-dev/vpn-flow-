const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/index.html','utf8');
const start=html.indexOf('let hfModuleAPI=0,'),end=html.indexOf('async function connect(){',start);
assert(start>=0&&end>start,'missing capability block');
let handler,timeout;
const c=vm.createContext({AbortController,LOCAL_TOKEN:'fixture',setTimeout:fn=>{timeout=fn;return 1},clearTimeout(){},fetch:(...a)=>handler(...a)});
vm.runInContext('let epoch=1;\n'+html.slice(start,end),c);
const run=s=>vm.runInContext(s,c), reply=(workstation,protocol='24.1')=>({ok:true,json:async()=>({ok:true,modules_api:1,host_protocol:protocol,workstation})});
(async()=>{
 handler=async()=>reply([{name:'file_search'}]);await run('hfProbeModules(epoch)');
 assert.equal(run("hfModuleActionAvailable('workstation',{action:'file_search'})"),true);
 assert.equal(run("hfModuleActionAvailable('workstation',{action:'screenshot'})"),false);
 handler=async()=>reply([]);await run('hfProbeModules(epoch)');
 assert.equal(run("hfModuleDeclarations([{name:'workstation',parameters:{properties:{action:{enum:['screenshot']}}}}]).length"),0);
 let resolve;handler=()=>new Promise(r=>resolve=r);let pending=run('hfProbeModules(epoch)');run('epoch++');resolve(reply([{name:'file_search'}]));await pending;assert.equal(run('hfModuleAPI'),0);
 pending=run('hfProbeModules(epoch)');timeout();resolve(reply([{name:'file_search'}]));await pending;assert.equal(run('hfModuleAPI'),0);
 handler=async()=>reply([{name:'file_search'}],'wrong');await run('hfProbeModules(epoch)');assert.equal(run('hfModuleAPI'),0);
 assert.equal(run("hfModuleActionAvailable('open_app',{app:'Freeform'})"),false);
 assert.equal(run("hfModuleActionAvailable('open_app',{app:'telegram'})"),true);
 handler=async()=>reply([]);await run('hfProbeModules(epoch)');
 assert.equal(run("hfModuleActionAvailable('minimize_app',{app:'Freeform'})"),false);
 handler=async()=>({ok:true,json:async()=>({ok:true,modules_api:1,window_api:1,host_protocol:'24.1',workstation:[]})});
 await run('hfProbeModules(epoch)');
 assert.equal(run("hfModuleActionAvailable('minimize_app',{app:'Freeform'})"),true);
 for(const action of ['restore','fullscreen','unfullscreen'])assert.equal(run("hfModuleActionAvailable('window_app',{app:'Freeform',action:"+JSON.stringify(action)+"})"),true);
 for(const action of ['focus','close_window','toggle'])assert.equal(run("hfModuleActionAvailable('window_app',{app:'Freeform',action:"+JSON.stringify(action)+"})"),false);
 handler=async()=>reply([]);await run('hfProbeModules(epoch)');
 assert.equal(run("hfModuleActionAvailable('minimize_app',{app:'Freeform'})"),false);
 const centerDecl="hfModuleDeclarations([{name:'window_app',description:'Window',parameters:{properties:{app:{type:'STRING'},action:{enum:['restore','center']}}}}])[0].parameters.properties.action.enum.includes('center')";
 const centerAction="hfModuleActionAvailable('window_app',{app:'Freeform',action:'center'})";
 assert.equal(run(centerDecl),false);assert.equal(run(centerAction),false);
 const windowReply=(api,center)=>({ok:true,json:async()=>({ok:true,modules_api:1,window_api:api,window_center:center,host_protocol:'24.1',workstation:[]})});
 for(const [api,flag,expected] of [[1,undefined,false],[1,'true',false],[1,false,false],[0,true,false],[1,true,true]]){
  handler=async()=>windowReply(api,flag);await run('hfProbeModules(epoch)');
  assert.equal(run(centerDecl),expected);assert.equal(run(centerAction),expected);
  assert.equal(run("hfModuleActionAvailable('window_app',{app:'',action:'center'})"),false);
 }
 handler=()=>new Promise(r=>resolve=r);pending=run('hfProbeModules(epoch)');run('epoch++');resolve(windowReply(1,true));await pending;
 assert.equal(run(centerDecl),false);assert.equal(run(centerAction),false);
 const screenActions="hfModuleDeclarations([{name:'screen',description:'Screen',parameters:{properties:{action:{enum:['inspect','capture','prepare_press','scene','scene_capture']}}}}])[0].parameters.properties.action.enum.join(',')";
 const tileActions="hfModuleDeclarations([{name:'window_app',description:'Window',parameters:{properties:{app:{type:'STRING'},action:{enum:['restore','tile_left','tile_right','fill']}}}}])[0].parameters.properties.action.enum.join(',')";
 for(const [api,tile,scene,allowTile,allowScene] of [[1,undefined,undefined,false,false],[1,'true','true',false,false],[0,true,true,false,true],[1,true,true,true,true],[1,false,false,false,false]]){
  handler=async()=>({ok:true,json:async()=>({ok:true,modules_api:1,window_api:api,window_tile:tile,screen_scene:scene,host_protocol:'24.1',workstation:[]})});
  await run('hfProbeModules(epoch)');
  assert.equal(run(screenActions),allowScene?'inspect,capture,prepare_press,scene,scene_capture':'inspect,capture,prepare_press');
  assert.equal(run(tileActions),allowTile?'restore,tile_left,tile_right,fill':'restore');
  for(const action of ['scene','scene_capture'])assert.equal(run("hfModuleActionAvailable('screen',{action:"+JSON.stringify(action)+"})"),allowScene);
  for(const action of ['tile_left','tile_right','fill'])assert.equal(run("hfModuleActionAvailable('window_app',{app:'Freeform',action:"+JSON.stringify(action)+"})"),allowTile);
  assert.equal(run("hfModuleActionAvailable('screen',{action:'press'})"),false);
  assert.equal(run("hfModuleActionAvailable('window_app',{app:'',action:'fill'})"),false);
 }
 const scenePressAllowed="hfModuleActionAvailable('screen',{action:'scene_prepare'})";
 for(const [scene,press,expected] of [[false,true,false],[true,'true',false],[true,undefined,false],[true,true,true]]){
  handler=async()=>({ok:true,json:async()=>({ok:true,modules_api:1,screen_scene:scene,screen_scene_press:press,host_protocol:'24.1',workstation:[]})});
  await run('hfProbeModules(epoch)');
  assert.equal(run(scenePressAllowed),expected);
  assert.equal(run("hfModuleDeclarations([{name:'screen',description:'Screen',parameters:{properties:{action:{enum:['inspect','scene_prepare']}}}}])[0].parameters.properties.action.enum.includes('scene_prepare')"),expected);
 }
 for(const [scene,press,adjust,expected] of [[true,true,true,true],[true,true,'true',false],[false,true,true,false],[true,false,true,false],[true,true,undefined,false]]){
  handler=async()=>({ok:true,json:async()=>({ok:true,modules_api:1,screen_scene:scene,screen_scene_press:press,screen_scene_adjust:adjust,host_protocol:'24.1',workstation:[]})});
  await run('hfProbeModules(epoch)');
  assert.equal(run("hfModuleActionAvailable('screen',{action:'scene_adjust',target:'increment'})"),expected);
  assert.equal(run("hfModuleActionAvailable('screen',{action:'scene_adjust',target:'arbitrary'})"),false);
  assert.equal(run("hfModuleDeclarations([{name:'screen',description:'Screen',parameters:{properties:{action:{enum:['inspect','scene_adjust']},target:{type:'STRING'}}}}])[0].parameters.properties.action.enum.includes('scene_adjust')"),expected);
  assert.equal(run("!!hfModuleDeclarations([{name:'screen',description:'Screen',parameters:{properties:{action:{enum:['inspect','scene_adjust']},target:{type:'STRING'}}}}])[0].parameters.properties.target"),expected);
 }
 const screenStart=html.indexOf('let screenImageID='),screenEnd=html.indexOf("$('screenSend').onclick",screenStart);
 assert(screenStart>=0&&screenEnd>screenStart);
 const elements=new Map();
 const element=id=>{if(!elements.has(id))elements.set(id,{hidden:true,textContent:'',disabled:false,src:''});return elements.get(id)};
 let pressResolve,pressReject,pressCalls=0,discardCalls=0,confirmPress=true,discardResolve;
 const sc=vm.createContext({$:element,window:{confirm:()=>confirmPress},safe:String,hfScreenDiscard:true,desktopPost:(path,args)=>{
  if(path==='/screen_discard'){assert.equal(args.id,'fixture');discardCalls++;return new Promise(resolve=>discardResolve=resolve);}
  assert.equal(path,'/screen_press');assert.equal(args.id,'fixture');pressCalls++;
  return new Promise((resolve,reject)=>{pressResolve=resolve;pressReject=reject});
 }});
 vm.runInContext(html.slice(screenStart,screenEnd),sc);
 const sr=s=>vm.runInContext(s,sc);
 assert.match(sr("hfScreenPressStatus({ok:true,status:'press_accepted',verification:'observed_not_confirmed',post_observation:{ok:true,status:'ui_structure_read',nodes:12,partial:true}})"),/12 элементов.*частичный анализ.*не подтверждено/);
 assert.match(sr("hfScreenPressStatus({ok:true,status:'press_accepted',verification:'observed_not_confirmed',post_observation:{ok:true,status:'ui_structure_read',nodes:97}})"),/требуется новый анализ/);
 assert.match(sr("hfScreenPressStatus({ok:true,status:'press_accepted'})"),/не подтверждено/);
 assert.match(sr("hfScreenPressStatus({ok:true,status:'adjustment_accepted'})"),/Изменение на один шаг.*не подтверждено/);
 assert.equal(sr("hfScreenVerb('increment')"),'Увеличить на один шаг');
 assert.equal(sr("hfScreenVerb('decrement')"),'Уменьшить на один шаг');
 assert.equal(sr("hfScreenVerb('arbitrary')"),null);
 assert.match(sr("hfScreenPressStatus({ok:true,status:'adjustment_accepted',adjustment_direction_observed:true})"),/Наблюдалось изменение в нужном направлении.*не подтверждено/);
 assert.match(sr("hfScreenPressStatus({ok:true,status:'adjustment_accepted',adjustment_direction_observed:'true'})"),/Изменение на один шаг принято/);
 assert.equal(sr("hfScreenPressStatus({ok:false,error:'AX denied'})"),'AX denied');
 sr("screenActionID='fixture'");let press=element('screenPress').onclick();
 sr("clearScreenPreview()");element('screenStatus').textContent='new observation';
 pressResolve({ok:true,status:'press_accepted'});await press;
 assert.equal(element('screenStatus').textContent,'new observation');
 assert.equal(element('screenTools').hidden,true);
 sr("screenActionID='fixture'");press=element('screenPress').onclick();
 sr("clearScreenPreview()");element('screenStatus').textContent='new observation 2';
 pressReject(new Error('old error'));await press;
 assert.equal(element('screenStatus').textContent,'new observation 2');
 sr("screenActionID='fixture'");press=element('screenPress').onclick();
 pressResolve({ok:true,status:'press_accepted'});await press;
 assert.match(element('screenStatus').textContent,/не подтверждено/);
 assert.equal(element('screenTools').hidden,false);assert.equal(pressCalls,3);
 sr("screenActionID='fixture'");confirmPress=false;
 let cancelled=element('screenPress').onclick();
 assert.equal(discardCalls,1);assert.equal(pressCalls,3);
 discardResolve({ok:true,status:'discarded'});await cancelled;
 assert.match(element('screenStatus').textContent,/отозваны/);
 sr("screenPendingID='fixture'");cancelled=element('screenDiscard').onclick();
 assert.equal(discardCalls,2);
 sr("clearScreenPreview()");element('screenStatus').textContent='new observation 3';
 discardResolve({ok:true,status:'discarded'});await cancelled;
 assert.equal(element('screenStatus').textContent,'new observation 3');
 console.log('PASS capability, scene observation, explicit revocation and stale UI fencing');
})().catch(e=>{console.error(e);process.exitCode=1});
