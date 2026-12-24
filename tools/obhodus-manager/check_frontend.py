#!/usr/bin/env python3
"""Render the real admin page with isolated fixtures and check inline JS."""
import re
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch
import manager as m

def main():
    with tempfile.TemporaryDirectory() as d:
        state=Path(d)
        stats={'link':'up','keys':{},'total':{'up':0,'down':0},'sessions':{}}
        diag={'vpn_active':True,'old_manager_active':True}
        with patch.object(m,'STATE',state), patch.object(m,'diagnostic',return_value=diag), patch.object(m,'ready',return_value=False), patch.object(m,'read_stats',return_value=stats), patch.object(m,'installed_revision',return_value=''):
            page=m.page('fixture',nonce='fixture')
        scripts=re.findall(r'<script nonce="fixture">(.*?)</script>',page,re.S)
        if len(scripts)!=1:
            raise SystemExit('Expected exactly one nonce-protected script')
        path=state/'frontend.js'
        path.write_text(scripts[0])
        subprocess.run(['node','--check',str(path)],check=True)
        for required in ('id="live-status"','id="payment-alert"','id="payment-alert-text"','id="billing-status"','data-history-bar="6"','data-ktalk-history-bar="6"','data-live="net_total"'):
            if required not in page:
                raise SystemExit('Missing frontend element: '+required)
        for removed in ('id="install-app"','value="set_billing"','Установить приложение'):
            if removed in page: raise SystemExit('Removed UI returned: '+removed)
        print('FRONTEND SYNTAX PASS')
        copy=re.search(r'/\* COPY_CONTROLLER_START \*/(.*?)/\* COPY_CONTROLLER_END \*/',scripts[0],re.S)
        if not copy: raise SystemExit('Missing copy controller')
        copy_harness=r'''
const assert=require("node:assert/strict"),vm=require("node:vm");
const code=__CONTROLLER__;
async function run(){
 const writes=[],requests=[];
 let denied=false,serviceDenied=false;
 const fixture=id=>"olcrtc-bundle://v1?mts=fixture&ktalk=fixture&key="+id+"&name=LTE-Permanent";
 function item(id){
  const input={value:"",hidden:true,focus(){this.focused=true},select(){this.selected=true}};
  const status={textContent:""};
  const button={dataset:{copyId:id},disabled:false,parentElement:{querySelector(k){return k==="input"?input:status}},addEventListener(k,v){this[k]=v}};
  return {input,status,button};
 }
 const a=item("owner"),b=item("guest");
 const document={querySelectorAll:()=>[a.button,b.button],querySelector:()=>({value:"csrf"})};
 const navigator={clipboard:{async writeText(v){if(denied)throw Error("denied"); writes.push(v)}}};
 vm.runInNewContext(code,{document,navigator,URLSearchParams,fetch:async(url,opt)=>{requests.push([url,opt.body.get("action"),opt.body.get("id"),opt.body.get("csrf")]);return {ok:!serviceDenied,json:async()=>({uri:fixture(opt.body.get("id"))})}}});
 await a.button.click(); await b.button.click();
 assert.deepEqual(writes,[fixture("owner"),fixture("guest")]);
 assert.equal(a.status.textContent,"Ключ скопирован");
 assert.equal(b.status.textContent,"Ключ скопирован");
 assert.equal(a.input.value,"");assert.equal(b.input.value,"");
 assert.deepEqual(requests,[["/","copy_bundle","owner","csrf"],["/","copy_bundle","guest","csrf"]]);
 denied=true;await b.button.click();
 assert.equal(b.input.hidden,false);assert.equal(b.input.value,fixture("guest"));assert.ok(b.input.focused&&b.input.selected);
 assert.equal(a.input.hidden,true);
 serviceDenied=true; await a.button.click();assert.equal(a.input.value,"");assert.equal(a.input.hidden,true);assert.match(a.status.textContent,/Ключ недоступен/);
 console.log("BUNDLE COPY CONTROLLER PASS");
}
run().catch(e=>{console.error(e);process.exitCode=1});
'''
        import json
        copy_test=state/'copy-test.js'
        copy_test.write_text(copy_harness.replace('__CONTROLLER__',json.dumps(copy[1])))
        subprocess.run(['node',str(copy_test)],check=True)
        creation=re.search(r'/\* CREATE_CONTROLLER_START \*/(.*?)/\* CREATE_CONTROLLER_END \*/',scripts[0],re.S)
        if not creation: raise SystemExit('Missing create controller')
        creation_harness=r'''
const assert=require("node:assert/strict"),vm=require("node:vm");
const code=__CONTROLLER__;
async function scenario(value,clipboardAllowed){
 const requests=[],writes=[],timers=[];
 const status={},input={hidden:true,focus(){this.focused=true},select(){this.selected=true}},
 fallback={hidden:true,addEventListener(k,v){this[k]=v}};
 const buttons=["create_bundle"].map(value=>({value,disabled:false}));
 const form={querySelectorAll:()=>buttons,addEventListener(k,v){this[k]=v}};
 const document={getElementById:k=>({"create-carrier":form,"create-copy-status":status,"create-copy-fallback":input,"create-copy-again":fallback}[k])};
 class FormData {constructor(f){this.f=f} [Symbol.iterator](){return [["id","fixture"],["name","Guest"],["csrf","fixture"]][Symbol.iterator]()}}
 const fixture="olcrtc-bundle://v1?mts=fixture&ktalk=fixture&key=test&name=LTE-Permanent";
 class ClipboardItem {constructor(items){this.items=items}}
 const navigator={clipboard:{async write(items){if(!clipboardAllowed)throw Error("denied");const blob=await items[0].items["text/plain"];writes.push(await blob.text())},async writeText(v){if(!clipboardAllowed)throw Error("denied");writes.push(v)}}};
 vm.runInNewContext(code,{document,FormData,URLSearchParams,ClipboardItem,Blob,navigator,fetch:(url,opt)=>{requests.push([url,opt.body.get("action")]);return Promise.resolve({ok:true,json:async()=>({uri:fixture})})},setTimeout:f=>timers.push(f),location:{replace(){}}});
 const b=buttons.find(b=>b.value===value);const event={submitter:b,preventDefault(){this.prevented=true}};
 await form.submit(event);await form.submit(event);
 assert.deepEqual(requests,[["/",value]]);
 assert.equal(event.prevented,true);
 if(clipboardAllowed){assert.deepEqual(writes,[fixture]);assert.equal(status.textContent,"Ключ создан · ссылка скопирована");assert.equal(timers.length,1)}
 else{assert.equal(input.value,fixture);assert.equal(input.hidden,false);assert.equal(fallback.hidden,false);assert.ok(input.focused&&input.selected);assert.deepEqual(writes,[])}
}
Promise.all([scenario("create_bundle",true),scenario("create_bundle",false)]).then(()=>console.log("CREATE AND COPY CONTROLLER PASS")).catch(e=>{console.error(e);process.exitCode=1});
'''
        creation_test=state/'creation-test.js'
        creation_test.write_text(creation_harness.replace('__CONTROLLER__',json.dumps(creation[1])))
        subprocess.run(['node',str(creation_test)],check=True)
        controller=re.search(r'/\* THEME_CONTROLLER_START \*/(.*?)/\* THEME_CONTROLLER_END \*/',scripts[0],re.S)
        if not controller: raise SystemExit('Missing fixed light controller')
        harness=r'''
const assert=require("node:assert/strict"),vm=require("node:vm");
const code=__CONTROLLER__;
const root={dataset:{theme:"dark"}},meta={};
const document={documentElement:root,querySelector:()=>meta};
const window={matchMedia(){throw Error("System appearance must not override fixed light")}};
const localStorage={getItem(){throw Error("Stored appearance must not override fixed light")},setItem(){throw Error("Unexpected persistence")}};
vm.runInNewContext(code,{document,window,localStorage});
assert.equal(root.dataset.theme,"light");assert.equal(meta.content,"#f6f6f6");
console.log("FIXED LIGHT APPEARANCE PASS");
'''
        test=state/'theme-test.js'
        test.write_text(harness.replace('__CONTROLLER__',json.dumps(controller[1])))
        subprocess.run(['node',str(test)],check=True)
        nav=re.search(r'/\* NAV_REFRESH_START \*/(.*?)/\* NAV_REFRESH_END \*/',scripts[0],re.S)
        if not nav: raise SystemExit('Missing navigation controller')
        harness=r'''
const assert=require("node:assert/strict"),vm=require("node:vm");
const code=__CONTROLLER__;
async function scenario(){
 const names=["home","access","traffic","system"], root={dataset:{},hidden:false};
 const screens=names.map(screen=>({dataset:{screen},hidden:false}));
 const listeners={},docListeners={},timers=new Map();
 let time=100000,seq=0,calls=0,scrolls=0,fail=false,resolveFetch=null,aborts=0,freshLabel="Доступен",stateWrites=0;
 function elem(){return {textContent:"",className:"",style:{},dataset:{},attrs:{},hidden:false,classList:{toggle(){}},querySelector(){return elem()},setAttribute(k,v){this.attrs[k]=v},removeAttribute(k){delete this.attrs[k]},addEventListener(k,v){this[k]=v}}}
 const links=names.map(n=>Object.assign(elem(),{hash:"#"+n}));
 const nodes=Object.fromEntries(["live-status","payment-alert","payment-alert-text","billing-status","home-payment","home-payment-text","home-payment-caption"].map(k=>[k,elem()]));
 const state=elem();let stateText="";Object.defineProperty(state,"textContent",{get(){return stateText},set(v){stateWrites++;stateText=v}});state.dataset.live="state";const ktalkState=elem();ktalkState.dataset.live="ktalk_state";const ktalkSync=elem();ktalkSync.dataset.live="ktalk_sync_short";const mtsSignal=elem();mtsSignal.dataset={kid:"fixture-key",carrierState:"mtslink"};const ktalkSignal=elem();ktalkSignal.dataset={kid:"fixture-key",carrierState:"ktalk"};
 const doc={hidden:false,documentElement:root,getElementById:k=>nodes[k],addEventListener:(k,v)=>docListeners[k]=v,querySelectorAll(q){
    if(q==="main > div[data-screen]")return screens;
    if(q==="[data-screen]")return root.dataset.screen?[root,...screens]:screens;
    if(q==="nav a")return links;
    if(q==="[data-live]")return [state,ktalkState,ktalkSync];
    if(q==="[data-live=state]")return [state];
    if(q==="[data-carrier-state]")return [mtsSignal,ktalkSignal];
    if(q==="[data-transport],[data-live=state],[data-live=ktalk_state],[data-live=ktalk_sync],[data-live=ktalk_sync_short]")return [state,ktalkState,ktalkSync];
    return [];
 }};
 const loc={hash:"#home"};
 const context={document:doc,window:{addEventListener:(k,v)=>listeners[k]=v,scrollTo(){scrolls++}},location:loc,history:{pushState(a,b,hash){loc.hash=hash}},Date:{now:()=>time},AbortController:class{constructor(){this.signal={}}abort(){aborts++}},setTimeout(fn,ms){timers.set(++seq,{fn,ms});return seq},clearTimeout(k){timers.delete(k)},fetch(){calls++;return new Promise(resolve=>{resolveFetch=()=>resolve({ok:!fail,json:async()=>({live:{available:true,healthy:true,ktalk_healthy:true,values:{state:freshLabel,ktalk_state:"Доступен",ktalk_sync_short:"Ключи не проверены"},users:{},transports:{"fixture-key":"Онлайн · Толк"},transport_default:"Офлайн"},history:{values:{},widths:[],activity:{}},carrier_states:{"fixture-key":{mtslink:{label:"Трафик за 5 мин",tone:"good",hint:"Recent traffic"},ktalk:{label:"Онлайн не проверен",tone:"muted",hint:"No sessions"}}},billing:{visible:false,text:"Через 18 дней",caption:"560 ₽",url:"https://play2go.cloud/"}})})})}};
 function visible(n){assert.equal(root.hidden,false);assert.equal(root.dataset.activeScreen,n);assert.deepEqual(screens.filter(s=>!s.hidden).map(s=>s.dataset.screen),[n]);assert.equal(links.filter(l=>l.attrs["aria-current"]==="location").length,1)}
 function click(n){let prevented=false;links[names.indexOf(n)].click({button:0,preventDefault(){prevented=true}});assert.ok(prevented);visible(n)}
 async function settle(){resolveFetch();await new Promise(r=>setImmediate(r));}
 vm.runInNewContext(code,context);
 visible("home");assert.equal(calls,1);
 click("access");click("traffic");click("system");assert.equal(calls,1);
 await settle();assert.equal(state.textContent,"Доступен");assert.equal(ktalkState.textContent,"Доступен");assert.equal(ktalkState.className,"good");assert.equal(ktalkSync.textContent,"Ключи не проверены");assert.equal(ktalkSync.className,"muted");assert.equal(mtsSignal.textContent,"Трафик за 5 мин");assert.match(mtsSignal.className,/good/);assert.equal(ktalkSignal.textContent,"Онлайн не проверен");assert.match(ktalkSignal.className,/muted/);
 time+=5000;click("home");assert.equal(calls,1);
 time+=5000;click("traffic");assert.equal(calls,1);
 loc.hash="#access";listeners.popstate();visible("access");assert.equal(calls,1);
 doc.hidden=true;docListeners.visibilitychange();assert.equal(timers.size,0);
 time+=60001;click("system");assert.equal(calls,1);
 doc.hidden=false;docListeners.visibilitychange();assert.equal(calls,2);
 fail=true;await settle();assert.equal(nodes["live-status"].textContent,"Нет связи · предыдущие данные");assert.equal(mtsSignal.textContent,"Нет свежих данных");assert.equal(ktalkSignal.textContent,"Нет свежих данных");assert.equal(state.textContent,"Нет свежих данных");assert.equal(ktalkState.textContent,"Нет свежих данных");assert.equal(ktalkSync.textContent,"Нет свежих данных");
 time+=10001;fail=false;click("home");assert.equal(calls,2);
 time+=50000;click("traffic");assert.equal(calls,3);await settle();
 assert.equal(nodes["live-status"].textContent,"");
 assert.equal(state.textContent,"Доступен");
 // The same snapshot does not assign the same text again.
 const priorWrites=stateWrites;time+=60001;click("access");assert.equal(calls,4);await settle();assert.equal(stateWrites,priorWrites);
 // A response racing with a hidden document is canceled/skipped and cannot alter stale UI.
 time+=60001;click("home");assert.equal(calls,5);doc.hidden=true;docListeners.visibilitychange();assert.equal(aborts,1);
 freshLabel="HIDDEN FIXTURE";await settle();assert.equal(state.textContent,"Доступен");assert.equal(timers.size,0);
 freshLabel="Доступен";doc.hidden=false;docListeners.visibilitychange();assert.equal(calls,6);await settle();
 assert.equal(state.textContent,"Доступен");assert.equal(stateWrites,priorWrites);
 assert.equal(timers.size,1);assert.ok(scrolls>=4);
 context.contentGesture={axis:"horizontal"};context.swipeMotion=null;freshLabel="DEFERRED FIXTURE";time+=60001;click("system");assert.equal(calls,7);await settle();assert.equal(state.textContent,"Доступен");context.contentGesture=null;context.flushDeferredLive();assert.equal(state.textContent,"DEFERRED FIXTURE");
 console.log("NAVIGATION AND REFRESH PASS");
}
scenario().catch(e=>{console.error(e);process.exitCode=1});
'''
        test=state/'nav-test.js'
        test.write_text(harness.replace('__CONTROLLER__',json.dumps(nav[1])))
        subprocess.run(['node',str(test)],check=True)

if __name__=='__main__': main()
