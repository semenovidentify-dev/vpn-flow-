#!/usr/bin/env python3
"""Read-only source gates; no compiler invoked."""
from pathlib import Path
import hashlib,json,sys
here=Path(__file__).parent.resolve();root=Path(sys.argv[1]);updater=Path(sys.argv[2]) if len(sys.argv)>2 else root
m=json.loads((here/'release-input.json').read_text());sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
assert m['version_name']=='36.0.12' and m['version_code']==100612 and m['compile_authorization']=='HOLD_UNTIL_USER_FEEDBACK_ON_36.0.11'
for path,digest in m['expected_changed_source_sha256'].items():assert sha(root/path)==digest,path
s=(root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt').read_text()
a=s[s.index('private fun cleanup(stopService:'):s.index('private suspend fun stopVisibleVpnProcesses()')]
checks={
 'explicit-LTE hold gate':'ExplicitLteRecovery372.decide(rtcLteRequestedLab' in s,
 'migration preserves start flags':'RetryStart361(isMigration, forceFullRestart, isRestart))' in s,
 'owner rechecked after suspend':'if (requestedGeneration != generation || !rtcLteRequestedLab)' in s,
 'wrong Wi-Fi callback rejected':'if (!ExplicitLteRecovery372.mayUse(rtcLteRequestedLab, upstream.transportOrNull()))' in s,
 'no native abort while cleanup pending':'hadPendingStartup && cleanupJob?.isActive != true && processCleanup372.pending() == null' in s,
 'explicit automation untouched':'AwgSmartHandoffPolicyLab.maySwitchToRtc' in s,
 'existing owner generation STOP fence':'networkLossFence.advance(cleanupGeneration)?.cancel()' in s,
 'RTC failure wait scoped':'waitForOverlappingLoss = rtcLteRequestedLab && (reason == "RTC failed" || reason == "RTC closed")' in s,
 'single truthful Disconnected publish only after ready':a.count('setStatus(VpnStatus.Disconnected)')==1 and a.index('CleanupDrain372.ready')<a.index('cleanupJob=null')<a.index('setStatus(VpnStatus.Disconnected)'),
 'cancelledOptions/startup join result checked':'cancelledOptions?.join(); cancelledStart?.join(); true' in a and 'if (startEnded)' in a,
 'bounded recheck':'delay(CLEANUP_RECHECK_MS372)' in a,
 'release process and local slots before status':'processCleanup372.finish(processCleanupOwner372,processBarrier)' in a and a.index('cleanupJob=null')<a.index('processBarrier.complete(Unit)'),
 'process gate blocks adaptive and automatic start':'processCleanup372.pending() != null ||' in s and '(processCleanup372.pending() ?: cleanupJob?.takeIf { it.isActive })' in s,
 'foreign destroyed service does not publish on owner':'!processCleanup372.owns(processCleanupOwner372, existingProcessCleanup)' in a,
 'raw native state not SOCKS health':'RustCore.backend?.let { it.isCoreRunning() || it.isOlcRunning() }' in a,
 'cleanup survives cancellation':'withContext(kotlinx.coroutines.NonCancellable)' in a,
 'actual residual resource flags checked':'residualHev,tun2socksToStop,socksProxy!=null' in a and 'rtcLive,awgLive,youtubeRuntime!=null,listenerLive' in a,
 'current-generation stop id preserved':'cleanupOwner361.stopId(generation)' in a and 'stopSelfResult(stopId)' in a,
}
path=updater/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
u=(path/'AwgUpdateSectionRc.kt').read_text();c=(path/'AwgSettingsCardLab.kt').read_text()
checks.update({
 'outlined update button':'OutlinedButton(onClick={\n  if(sourceReady!=true){setup()}' in u,
 'full width minimum accessible height and rounded theme':'fillMaxWidth().heightIn(min=52.dp),shape=RoundedCornerShape(16.dp)' in u,
 'content spacing':'contentPadding=PaddingValues(horizontal=16.dp,vertical=12.dp)' in u and 'Arrangement.spacedBy(10.dp)' in c,
 'app updater distinct heading':'Обновления приложения' in c and c.count('AwgUpdateSectionRc()')==1,
 'check access and busy gate preserved':'enabled=!busy&&sourceReady!=null' in u and 'else{busy=true;scope.launch{performCheck()}}' in u,
 'same token setup/store and validation flow':'client.savePrivateReadToken(value)' in u and 'sourceReady=client.privateSourceConfigured()' in u and 'PasswordVisualTransformation()' in u,
 'download/install and progress preserved':'client.downloadPrivateRelease(candidate){progress=it}' in u and 'client.verifyForInstall(apk)' in u and 'client.installIntent(apk)' in u and 'LinearProgressIndicator' in u,
 'all user status states kept':all(t in u for t in ['Установлена актуальная версия','Проверяем обновления…','Загружаем Обходус','Версия ${apk.catalog.versionName} готова к установке','Не удалось проверить обновления']),
 'WiFi key import preserved':'import.launch(arrayOf(' in c and 'AwgLabBackendAccess.backend' in c,
})
for label,ok in checks.items(): assert ok,label;print('PASS',label)
print(f'NETWORK_372_SOURCE_GATES_PASS {len(checks)} version=36.0.12 code=100612 compile=HOLD')
