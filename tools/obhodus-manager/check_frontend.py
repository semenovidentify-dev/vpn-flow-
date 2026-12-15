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

if __name__=='__main__': main()
