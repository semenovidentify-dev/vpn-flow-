#!/usr/bin/env python3
"""Replace only legacy five-still frame assertions in the RC capture; preserve all other behavioral gates."""
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
def region(a,b,v):
 global s
 i=s.index(a);j=s.index(b,i);s=s[:i]+v+s[j:]
region('def portal_frames(log,phase):','inject("Off","Off","Disconnected");r=scan("portal-cancel-off")','''def ring_values(log,mode):
 return [float(x) for x in re.findall(r"UIProofRC2 angle mode="+mode+r" visible=true value=([0-9.]+)",log)]
def ring_modes(log):
 return re.findall(r"UIProofRC2 mode=(\\w+) visible=(true|false) reduce=(true|false) angle=([0-9.]+)",log)
log=portal_logs();(out/"portal-frame-logcat.txt").write_text(log)
angles=ring_values(log,"Pending")
assert len(angles)>=10 and angles==sorted(angles) and max(angles)==270 and not ring_values(log,"On"),(angles,log[-6000:])
assert all(x<=270 for x in angles),angles
time.sleep(3)
r=scan("portal-pending-hold-later");check_primary(r,"Отмена",low=False)
assert ring_values(portal_logs(),"Pending")==angles,"Ring restarted while waiting"
assert tap("Настройки"),labels(tree());r=scan("portal-pending-hidden-by-settings")
assert "Подключения" in labels(r),labels(r)
shell("input","swipe","270","1000","850","1000","360");r=scan("portal-pending-reopened-hold");check_primary(r,"Отмена",low=False)
assert ring_values(portal_logs(),"Pending")==angles,"Ring restarted behind settings or on reopening"
print("RC2_ACTUAL_CONTINUOUS_ANGLE_CEILING_AND_HIDDEN_HOLD_PASS",angles)
''')
# Exercise actual confirmation from pending (rather than an immediate fully-connected entry).
a='inject("Active","Off","Connected");r=scan("portal-global-on")'
assert a in s;s=s.replace(a,'inject("Starting","Off","Connecting",wait=0);time.sleep(2)\ninject("Active","Off","Connected");r=scan("portal-global-on")',1)
region('assert "Off" in portal_frames(log,"Disconnected")','for k,v in before.items():','''modes=ring_modes(log)
assert any(m=="Off" and v=="true" for m,v,_,_ in modes),modes
assert ring_values(log,"On") and max(ring_values(log,"On"))==360,(modes,log[-6000:])
assert all(float(a)<=270 for m,_,_,a in modes if m=="Pending"),modes
# Separate actual reduced-motion setting; a real pending phase may go
# straight to Hold, never On. A fresh activity reads the system scale.
shell("settings","put","global","animator_duration_scale","0")
shell("am","force-stop",pkg);shell("am","start","-n",pkg+"/"+launch);time.sleep(3)
adb("logcat","-c",check=False)
inject("Starting","Off","Connecting")
r=scan("portal-reduced-motion-hold");check_primary(r,"Отмена",low=False)
reduced=portal_logs();(out/"portal-reduced-motion-logcat.txt").write_text(reduced)
assert ("Pending","true","true","270.0") in ring_modes(reduced) and not ring_values(reduced,"Pending") and not ring_values(reduced,"On"),reduced[-5000:]
inject("Off","Off","Disconnected")
print("AWG371_ACTUAL_REDUCED_MOTION_HOLD_WITHOUT_ON_PASS")
''')
compile(s,str(p),'exec');p.write_text(s)
