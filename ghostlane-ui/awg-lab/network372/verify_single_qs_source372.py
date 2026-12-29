#!/usr/bin/env python3
"""Read-only routing/ownership source gate; no drawable or manifest mutation."""
from pathlib import Path
import sys
repo=Path(sys.argv[1]);effective=Path(sys.argv[2]);home=repo/'ghostlane-ui/awg-lab/home369';tile=(home/'AdaptiveTile369.kt').read_text();control=(home/'AdaptiveRouteControl369.kt').read_text();manifest=(home/'apply_adaptive_tile369.py').read_text();workflow=(home/'apply_verified_home369.sh').read_text();choice=(home/'AdaptiveHome369.kt').read_text();service=(effective/'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt').read_text()
checks={
 'single tile gate enabled in existing source overlay':'apply_adaptive_tile369.py" "$upstream" --retire-wifi' in workflow and 'len(tiles)==1' in workflow,
 'legacy Wi-Fi and original generic declarations removed':'ObhodusWifiTileLab' in manifest and r'\.QuickSettingsTileService' in manifest and 'len(services)==1' in manifest,
 'preserve installed LTE ComponentName / generic title':'class ObhodusLteTileLab:AdaptiveTile369()' in manifest and 'tile.label="Обходус"' in tile,
 'click recomputes actual selected path':'val now=AdaptiveRouteControl369.snapshot(this)' in tile and 'adaptiveTap369(shown,now)' in tile,
 'one explicit adaptive start, no implicit switching':'AdaptiveAction369.Start->AdaptiveRouteControl369.start(this,now.route==AdaptiveRoute369.Wifi)' in tile and 'AdaptiveAction369.Stop,AdaptiveAction369.Cancel->AdaptiveRouteControl369.stop(this)' in tile,
 'only listening lifecycle updates tile':'override fun onStopListening(){release();super.onStopListening()}' in tile and 'monitor?.stop();monitor=null' in tile,
 'global proof for active tile':'s.active->Tile.STATE_ACTIVE' in tile and 'choice.active' in choice and 'ownedPhase==ObhodusPhase.Connected&&global==ObhodusPhase.Connected' in choice,
 'held/current owner wins over network choice':'if(owner!=null||global==ObhodusPhase.Connected' in choice and 'if(ownedPhase==ObhodusPhase.Failed||global==ObhodusPhase.Failed)' in choice,
 'physical selector and reservation gate shared':'AwgControlLab.effectivePhysicalNetwork369(context)' in control and 'pending.compareAndSet(0L,token)' in control and 'AdaptiveAction369.Start&&now.route==' in control,
 'no unattended native invocation':'AwgControlLab.request(context,if(wifi)AwgControlLab.START else AwgControlLab.START_RTC_LTE,adaptiveToken=token)' in control and 'onStartListening(){' in tile and 'ContextCompat.startForegroundService' not in tile,
 'cleanup gate and strict LTE guard inherited':'processCleanup372.pending() != null ||' in service and 'ExplicitLteRecovery372.decide(rtcLteRequestedLab' in service,
}
for label,ok in checks.items(): assert ok,label;print('PASS',label)
print(f'SINGLE_ADAPTIVE_QS_SOURCE_GATES_372_PASS {len(checks)} compile=HOLD')
