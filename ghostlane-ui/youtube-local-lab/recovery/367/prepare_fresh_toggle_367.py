#!/usr/bin/env python3
"""367: permit a fresh explicit tap after Android removes its own VPN.
The previous remembered capability snapshot could permanently disable the
switch after OFF. Never add polling or relax the real explicit-action guard.
"""
from pathlib import Path
import hashlib,sys
root=Path(sys.argv[1]).resolve()
p=root/"sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt"
assert hashlib.sha256(p.read_bytes()).hexdigest()=="ba598d7c4464a3e7b6bad611489486d1666a5042663df9e367db45de4950d5fc","Unexpected 366 UI baseline"
s=p.read_text()
stale="""        val otherVpn=remember(homeState.isVpnConnected,homeState.isVpnLoading){
            !homeState.isVpnConnected && SmartConnectionControl334.otherVpnVisible340(context)
        }
"""
assert s.count(stale)==1
s=s.replace(stale,"""        // A previously visible VPN may have disappeared while this screen
        // stayed open. Recheck on an explicit ON tap; do not cache visibility
        // in a render gate or create an additional network monitor.
""") 
old="togglePending=youtubeTogglePending,canEnable=!otherVpn && !systemManaged && !homeState.isVpnLoading,"
new="togglePending=youtubeTogglePending,canEnable=!systemManaged && !homeState.isVpnLoading,"
assert s.count(old)==1
s=s.replace(old,new)
# Foreign VPN visibility must still be checked before VpnService.prepare;
# system-managed and busy render guards must remain in effect.
gate=s.index("onEnabledChange={ on ->",s.index("val youtubeBinding="))
end=s.index("onUpdateStrategies=",gate)
action=s[gate:end]
assert "if(on && !homeState.isVpnConnected)" in action
assert action.index("SmartConnectionControl334.otherVpnVisible340(context)") < action.index("VpnService.prepare(context)") < action.index("applyYoutubePreference(true,true)")
assert "Другой VPN активен" in action
assert new in s
p.write_text(s)
print("OBHODUS_367_FRESH_EXPLICIT_TOGGLE_GUARD PASS")
