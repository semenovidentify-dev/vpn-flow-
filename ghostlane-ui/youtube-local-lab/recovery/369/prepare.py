"""Exact 368 Android overlay. No native/core or manifest modifications."""
import hashlib,sys,shutil
from pathlib import Path
root=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app'
def edit(path,changes):
 p=root/path
 s=p.read_text()
 for old,new in changes:
  assert s.count(old)==1,(str(p),old[:80],s.count(old))
  s=s.replace(old,new,1)
 p.write_text(s)
edit('vpn/YoutubeManualUpdate353.kt',[
 ('''        var completed=false''','''        var completed=false
        var skipped369=false'''),
 ('''            } ?: run {phase(ManualUpdatePhase353.FailedRetained,null);return}''','''            } ?: run {
                if(skipped369)org.olcbox.app.vpn.service.OlcboxVpnState.addLog("YouTube auto update: cached")
                else phase(ManualUpdatePhase353.FailedRetained,null)
                return
            }'''),
 ('''        restore:suspend (TypedDpiProgram)->Boolean) {''','''        restore:suspend (TypedDpiProgram)->Boolean,auto369:Boolean=false) {'''),
 ('''                val source=YoutubeTypedStrategySource.fetch(''','''                val now=System.currentTimeMillis()/1000
                val last=s.snapshot().lastCheckedEpochSeconds
                // A proven working profile does not need a fresh network request
                // on every enable. Manual recovery always bypasses this gate.
                if(auto369 && s.snapshot().networks[key]?.current?.program==prior &&
                    YoutubeActivationBudget369.fresh(now,last)){
                    skipped369=true
                    return@withContext null
                }
                val source=YoutubeTypedStrategySource.fetch('''),
 ('''            val plan=s.startProbe(token,operation,source,SystemClock.elapsedRealtime())''','''            if(auto369 && s.lastWorking(token,operation)?.program==prior){
                // Fresh metadata was checked; leave a proven live route untouched.
                completed=true
                return
            }
            // Automatic use is bounded to one candidate only, with the original
            // six-second media proof timeout. Manual recovery retains the verified
            // full plan and all its existing safety/rollback checks.
            val selected=if(auto369)source.copy(candidates=YoutubeActivationBudget369.automaticCandidates(source.candidates)) else source
            val plan=s.startProbe(token,operation,selected,SystemClock.elapsedRealtime())''')
])
edit('vpn/service/OlcboxVpnService.kt',[
 ('''    @Volatile private var youtubeUpdateJob: Job? = null''','''    @Volatile private var youtubeUpdateJob: Job? = null
    // Exactly one initial refresh and one local-start retry per enable cycle.
    // No periodic scheduling or new WakeLock.
    private val youtubeBudget369=org.olcbox.app.vpn.YoutubeActivationBudget369()'''),
 ('''        youtubeRequested=false
        youtubeOnlyRequested=false
        cancelYoutubeUpdate364()''','''        youtubeRequested=false
        youtubeOnlyRequested=false
        youtubeBudget369.reset()
        cancelYoutubeUpdate364()'''),
 ('''            youtubeRequested = experimentStillEnabled && !bySystem &&''','''            val previouslyRequested369=youtubeRequested
            youtubeRequested = experimentStillEnabled && !bySystem &&'''),
 ('''            val isRestart=shouldRestartForStartCommand()
            startedBySystem=bySystem''','''            if(youtubeRequested && !previouslyRequested369){
                youtubeBudget369.reset()
            }
            val isRestart=shouldRestartForStartCommand()
            startedBySystem=bySystem'''),
 ('''                updateNotification("YouTube: waiting for Wi-Fi")
                runtime.stop()
                return true''','''                updateNotification("YouTube: waiting for Wi-Fi")
                runtime.stop()
                YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Held)
                retryYoutubeStartup369(requestedGeneration,runtime,upstream)
                return true'''),
 ('''                updateNotification("YouTube: waiting for safe connection")
                return true''','''                updateNotification("YouTube: waiting for safe connection")
                YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Held)
                retryYoutubeStartup369(requestedGeneration,runtime,upstream)
                return true'''),
 ('''            YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.LocalWifi)
            // One local-only baseline;''','''            YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.LocalWifi)
            if(upstream!=null)refreshYoutube369(requestedGeneration,runtime,upstream)
            // One local-only baseline;'''),
 ('''    @Synchronized
    private fun cancelYoutubeUpdate364(){''','''    private fun retryYoutubeStartup369(requestedGeneration:Long,runtime:YoutubeRuntime353,network:Network?){
        if(!youtubeRequested || requestedGeneration!=generation || network==null ||
            currentNetwork!=network || !YoutubeExperimentPrefs353.enabled(this) ||
            !runtime.physicalNetwork(network).validated ||
            runtime.physicalNetwork(network).kind!=DpiPhysical.Wifi ||
            !youtubeBudget369.claimRetry())return
        addLog("YouTube startup: one bounded restart")
        waitAndRetry361(requestedGeneration,"YouTube: reconnecting","local YouTube startup failed",
            RetryStart361(true,true,true))
    }

    @Synchronized
    private fun refreshYoutube369(requestedGeneration:Long,runtime:YoutubeRuntime353,network:Network){
        if(youtubeUpdateJob?.isCompleted==false || !youtubeRequested || !youtubeLocalOnly ||
            !YoutubeExperimentPrefs353.enabled(this) || !YoutubeExperimentControl353.ownsDisable366(youtubeDisableOwner366) ||
            requestedGeneration!=generation || runtime!==youtubeRuntime || currentNetwork!=network ||
            !youtubeBudget369.claimRefresh())return
        requestYoutubeUpdate369(true)
    }

    @Synchronized
    private fun cancelYoutubeUpdate364(){'''),
 ('''    @Synchronized
    private fun requestYoutubeUpdate():Boolean {''','''    private fun requestYoutubeUpdate():Boolean = requestYoutubeUpdate369(false)

    @Synchronized
    private fun requestYoutubeUpdate369(auto369:Boolean):Boolean {'''),
 ('''                        if(owns()) YoutubeExperimentControl353.update(phase,date)''','''                        if(owns()) {
                            YoutubeExperimentControl353.update(phase,date)
                            addLog("YouTube ${if(auto369)"auto" else "manual"} update: ${phase.name}")
                        }'''),
 ('''                        restored
                    })''','''                        restored
                    },auto369=auto369)''')
])
edit('ui/activities/YoutubeExperimentUiState353.kt',[
 ('"Локальный режим активен"','"Подключено"'),
 ('"Ожидание безопасного подключения"','"Не подключено"'),
 ('"Локальный режим недоступен"','"Не удалось подключиться"'),
 ('"Проверяем стратегии по Wi-Fi…"','"Восстанавливаем…"'),
 ('"Стратегия доступа к видео сохранена" else "Сохранение стратегии не подтверждено"','"Подключение проверено" else "Видео не проверено"'),
 ('"Не удалось обновить. Настройки сохранены."','"Видео не проверено"'),
 ('"Нет совместимых стратегий. Настройки сохранены."','"Новые настройки не найдены"'),
 ('"Загружаем стратегии…"','"Подключаем…"'),
 ('"Для проверки откроется YouTube. Запустите видео."','"Откройте YouTube и запустите видео."')
])
edit('ui/activities/YoutubeExperimentSettingsCard353.kt',[
 ('''YoutubeLocalModeUi353.NeedsConsent, YoutubeLocalModeUi353.Unavailable -> true''','''YoutubeLocalModeUi353.NeedsConsent, YoutubeLocalModeUi353.Unavailable,
                    YoutubeLocalModeUi353.LocalWifiActive, YoutubeLocalModeUi353.WaitingForWifi,
                    YoutubeLocalModeUi353.StandardVpn -> true'''),
 ('''                val showState = state.strategyUpdate.busy || when (state.strategyUpdate) {
                    YoutubeStrategyUpdateUi353.NoCompatible, YoutubeStrategyUpdateUi353.FailedRetained,
                    YoutubeStrategyUpdateUi353.CancelledRetained, YoutubeStrategyUpdateUi353.StorageUnavailable,
                    YoutubeStrategyUpdateUi353.RolledBack -> true
                    else -> false
                }''','''                val showState = state.strategyUpdate.busy'''),
 ('''Text("Обновить YouTube без рекламы", style = MaterialTheme.typography.labelLarge)''','''Text("Восстановить YouTube", style = MaterialTheme.typography.labelLarge)'''),
 ('"Откроется YouTube. Запустите видео."','"Откройте YouTube и запустите видео."')
])
edit('ui/activities/AndroidMainScreen.kt',[
 ('''                    // Explicit user action starts the official app for real
                    // media-flow evidence. No accessibility/usage permission.
                    val launch=context.packageManager.getLaunchIntentForPackage("com.google.android.youtube")
                    if(launch!=null)runCatching{context.startActivity(launch)}''','''                    // User chooses when to open YouTube. No activity launch,
                    // accessibility permission or synthetic traffic.''')
])
for source,name in [('jvmAndroidMain','YoutubeActivationBudget369.kt'),('jvmTest','YoutubeActivationBudget369Test.kt')]:
    target=Path(sys.argv[1])/'sharedUI/src'/source/'kotlin/org/olcbox/app/vpn'/name
    assert not target.exists()
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(Path(__file__).parent/name,target)
print('35.7 YT source overlay applied; Android/JVM only')
