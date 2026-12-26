#!/usr/bin/env python3
"""366: event-only preference OFF, independent native shutdown and exact baseline restoration.
Apply exclusively to the audited 365 effective Android source.
"""
from pathlib import Path
import hashlib,sys,subprocess
root=Path(sys.argv[1]).resolve()
expected={'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt': 'd90d2af0a306f3bd47e973451d92fde76d5140263e45869ed0807a6d59bf47c9', 'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/YoutubeExperimentControl353.kt': 'd58ae00a3246bed7cf0157ef7797806ac14a77895af3d2431ab8583fac6cb095', 'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/YoutubeExperimentPrefs353.kt': 'd43f3761e00f7633719e43315930f49f51b2f7c0b81ca3e1ed4a852aab251807', 'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt': '78d164694e365fb46467cc1912e8d9f6f43fd974d4386f8465f3bf5070589e3a', 'sharedUI/src/jvmAndroidMain/kotlin/org/olcbox/app/vpn/YoutubeDisableSignal366.kt': None, 'sharedUI/src/jvmTest/kotlin/org/olcbox/app/vpn/YoutubeDisableSignal366Test.kt': None}
for path,sha in expected.items():
    p=root/path
    assert (not p.exists() if sha is None else hashlib.sha256(p.read_bytes()).hexdigest()==sha),(path,"unexpected baseline")
subprocess.run(["patch","--batch","--forward","--fuzz=0","-p1","-i",str(Path(__file__).with_name("youtube-disable-366.patch").resolve())],cwd=root,check=True)
print("OBHODUS_366_PREFERENCE_OFF_SOURCE PASS")
