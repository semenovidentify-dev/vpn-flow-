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
        for required in ('id="live-status"','id="payment-alert"','id="payment-alert-text"','id="billing-status"','data-history-bar="6"','data-live="net_total"'):
            if required not in page:
                raise SystemExit('Missing frontend element: '+required)
        for removed in ('id="install-app"','value="set_billing"','Установить приложение'):
            if removed in page: raise SystemExit('Removed UI returned: '+removed)
        print('FRONTEND SYNTAX PASS')
        controller=re.search(r'/\* THEME_CONTROLLER_START \*/(.*?)/\* THEME_CONTROLLER_END \*/',scripts[0],re.S)
        if not controller: raise SystemExit('Missing theme controller')
        # Execute the shipped controller with simulated browser state and events.
        harness=r'''
const assert=require("node:assert/strict"),vm=require("node:vm");
const code=__CONTROLLER__;
function browser(saved,dark,blocked=false){
 const listeners={},storage={},media={matches:dark,addEventListener:(k,fn)=>listeners.media=fn};
 if(saved!==null)storage["obhodus-manager-theme"]=saved;
 function element(choice){return {dataset:{themeChoice:choice},attrs:{},setAttribute(k,v){this.attrs[k]=v},addEventListener(k,fn){this[k]=fn}}}
 const buttons=["system","light","dark"].map(element),toggle=element(),root={dataset:{}},meta={};
 const document={documentElement:root,querySelector:()=>meta,querySelectorAll:()=>buttons,getElementById:()=>toggle};
 const localStorage={getItem:k=>{if(blocked)throw Error("blocked");return storage[k]??null},setItem:(k,v)=>{if(blocked)throw Error("blocked");storage[k]=v}};
 vm.runInNewContext(code,{document,window:{matchMedia:()=>media},localStorage});
 return {root,meta,buttons,toggle,storage,change(v){media.matches=v;listeners.media()}};
}
let b=browser(null,true);
assert.equal(b.root.dataset.theme,"dark");
assert.equal(b.buttons[0].attrs["aria-pressed"],"true");
b.change(false);assert.equal(b.root.dataset.theme,"light");
b.toggle.click();assert.equal(b.root.dataset.theme,"dark");
assert.equal(b.storage["obhodus-manager-theme"],"dark");
b.change(false);assert.equal(b.root.dataset.theme,"dark");
b.buttons[1].click();assert.equal(b.root.dataset.theme,"light");
assert.equal(b.meta.content,"#f3f2f5");
assert.equal(browser("light",true).root.dataset.theme,"light");
assert.equal(browser("dark",false).root.dataset.theme,"dark");
b.buttons[0].click();b.change(true);assert.equal(b.root.dataset.theme,"dark");
b=browser("invalid",false,true);assert.equal(b.root.dataset.theme,"light");b.toggle.click();assert.equal(b.root.dataset.theme,"dark");
console.log("THEME CONTROLLER PASS");
'''
        import json
        test=state/'theme-test.js'
        test.write_text(harness.replace('__CONTROLLER__',json.dumps(controller[1])))
        subprocess.run(['node',str(test)],check=True)

if __name__=='__main__': main()
