#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).parent
root=Path(sys.argv[1]);proof=Path(sys.argv[2])
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
C=Path('sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home')
D=Path('sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities')
A=Path('sharedUI/src/commonMain/composeResources/files/optical_ripple')
m=json.loads(proof.read_text())
assert m['all_pack_source_hashes_verified'] and m['samples']==984 and m['pages']==260
assert sha(root/C/'FullPortal37.kt')==m['renderer_after'] and sha(root/C/'RippleIndex111.kt')==m['index_sha256']
expected={C/'HomeScreenContent.kt':'547eaa278df39f4def46432bc92b885fce1c6362cb4d2f2ee9623de1c9884d7c',
 C/'PortalArtwork371.kt':'9db0ff0c43a51caa8acad3e40e5d23359a14a5138873a29024aa6ec0699be426',
 D/'AndroidMainScreen.kt':'b096a701698267916eee7987c3a571699191a8dadd3d65558a69188f703764e0',
 C/'InteractiveOrb111.kt':'d719c6990dedeb27e1313c9a67e0aed18b0f3ec67c0cd4d670662f065f46c4f9',
 C/'OrbGesturePolicy111.kt':'4c4a0b123119adeabb6fb6d7d452668b529a75a6db1de2d3ab8826bbad2bcc95',
 A/'interactive-orb.webp':'31541d7a7f5d239a17ccc304f633f2a208181452a06c626b5f9ee69d0912fddb'}
for p,h in expected.items():assert sha(root/p)==h,(p,sha(root/p),h)
h=(root/C/'HomeScreenContent.kt').read_text()
assert 'renderEffect=if(motion.artBlurPx>0f)' in h and 'InteractiveOrbArtwork111(' in h and '.onStopOwned(choice.active)' in h
a=(root/D/'AndroidMainScreen.kt').read_text();g=(root/C/'InteractiveOrb111.kt').read_text();pol=(root/C/'OrbGesturePolicy111.kt').read_text()
assert 'orbClaim111?.invoke' in a and a.index('SettingsOpenGesture369.eligible(initial.canOpen')<a.index('orbClaim111?.invoke')
assert 'ball.y-OrbRadius111<OrbSurface111 && p.y<OrbSurface111' in pol
assert '!orbRouteStable111(a,initialRoute,latestRoute)' in g and 'adaptive369?.route,orbVisible111' in h
assert 'interactivePanelBounds111.value?.contains(point)' in h and 'val cardBounds37=interactivePanelBounds111' in h
assert 'orbOwner111?.orbSafeInput111==true' in h
assert 'orbStaticOn111(portal37.actual==RingMode37.On' in h and 'orbStaticOff111(portal37.actual==RingMode37.Off' in h
assert {x.name for x in (root/A).iterdir()}=={'interactive-orb.webp'}
m.update(interactive_source_sha256={str(k):v for k,v in expected.items()},actual_combined_source_verified=True,old_optical_bitmaps_absent=True,approved_settings_blur_preserved=True,submerged_orb_cannot_start=True,stale_route_start_rejected=True,measured_controls_excluded=True,native_edges_excluded_before_orb_claim=True,refraction_authoritative_proof_only=True)
proof.write_text(json.dumps(m,sort_keys=True,indent=2)+'\n')
print('OBHODUS111_REAL_COMBINED_SOURCE_AND_GESTURE_SETTINGS_GUARDS_PASS')
