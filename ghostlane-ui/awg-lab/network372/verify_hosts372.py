#!/usr/bin/env python3
"""Optional HOST-ONLY test compilation, run only after separate authorization. No Gradle/CI/APK."""
from pathlib import Path
import subprocess,sys,tempfile
here=Path(__file__).parent.resolve();root=Path(sys.argv[1]).resolve();compiler=Path(sys.argv[2]).resolve()
assert '--authorized-host-only' in sys.argv[3:], 'Host compile is held by default; source-only gate available'
common=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app';jvm=root/'sharedUI/src/jvmAndroidMain/kotlin/org/olcbox/app';android=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app'
s=(android/'vpn/service/OlcboxVpnService.kt').read_text();start=s.index('private suspend fun awaitLoss332(');end=s.index('\n}',s.index('private suspend fun recoveryReady332('))+2
snippet=s[start:end].replace('private suspend fun','internal suspend fun');cp=compiler/'lib/kotlinx-coroutines-core-jvm.jar'
with tempfile.TemporaryDirectory(prefix='obhodus372-host-') as d:
 build=Path(d);helper=build/'RecoveryHelpers.kt';helper.write_text('package org.olcbox.app.vpn.service\nimport kotlinx.coroutines.*\n'+snippet+'\n')
 groups=[('lte','org.olcbox.app.vpn.service.RecoveryHostTestKt',[android/'vpn/service/ExplicitLteRecovery372.kt',here/'RecoveryHostTest.kt',helper,common/'vpn/UpstreamNetworkSelector.kt',jvm/'vpn/TunnelSession.kt',jvm/'vpn/service/LifecycleRetry361.kt',jvm/'vpn/service/NetworkLossFence359.kt']),('cleanup','org.olcbox.app.vpn.service.CleanupHostTestKt',[android/'vpn/service/CleanupDrain372.kt',here/'CleanupHostTest.kt',jvm/'vpn/service/LifecycleRetry361.kt',jvm/'vpn/NativeTunnelRun.kt',common/'ui/features/home/ObhodusPhase.kt',common/'ui/features/home/AdaptiveHome369.kt']),('versions','org.olcbox.app.ui.activities.VersionDisplay372TestKt',[android/'ui/activities/VersionDisplay372.kt',here/'VersionDisplay372Test.kt']),('raised-home','org.olcbox.app.ui.features.home.RaisedHomeGeometry372TestKt',[common/'ui/features/home/RaisedHomeGeometry372.kt',here/'RaisedHomeGeometry372Test.kt'])]
 for name,main,paths in groups:
  jar=build/(name+'.jar');subprocess.run([str(compiler/'bin/kotlinc'),*map(str,paths),'-cp',str(cp),'-include-runtime','-d',str(jar)],check=True)
  subprocess.run(['java','-cp',str(jar)+':'+str(cp),main],check=True)
