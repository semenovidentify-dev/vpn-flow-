#!/usr/bin/env python3
"""Apply a minimal Android YouTube activation and truthful-UI fix to
the verified 35.7.1 effective source (not a claim of fixed playback)."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])
a=root/"sharedUI/src/androidMain/kotlin/org/olcbox/app"
def edit(rel, old, new):
 p=a/rel
 data=p.read_text()
 if data.count(old)!=1:
  raise SystemExit(f"unsafe anchor count {rel}: {data.count(old)}")
 p.write_text(data.replace(old,new,1))
control="vpn/YoutubeExperimentControl353.kt"
edit(control,"val update:ManualUpdatePhase353?=null,val lastApplied:Long?=null)",
             "val update:ManualUpdatePhase353?=null,val lastApplied:Long?=null, val mediaConfirmed:Boolean=false)")
edit(control,"val updateSlot368=UpdateSlot368()",
             "val updateSlot368=UpdateSlot368()\n    val enableRunningSlotLab=UpdateSlot368()")
edit(control,"current.value=if(enabled)old.copy(enabled=true,mode=mode) else State()",
'''current.value=if(enabled)old.copy(enabled=true,mode=mode,
            mediaConfirmed=old.mediaConfirmed && mode==Mode.LocalWifi,
            update=if(mode==Mode.Starting) null else old.update) else State()''')
edit(control,"if(old.enabled)current.value=old.copy(mode=Mode.Held)",
             "if(old.enabled)current.value=old.copy(mode=Mode.Held,mediaConfirmed=false)")
edit(control,"if(old.enabled)current.value=old.copy(update=phase,lastApplied=date?:old.lastApplied)",
'''if(old.enabled)current.value=old.copy(update=phase,lastApplied=date?:old.lastApplied,
            mediaConfirmed=when(phase){
                ManualUpdatePhase353.Applied->date!=null
                ManualUpdatePhase353.Fetching, ManualUpdatePhase353.UpToDate->old.mediaConfirmed
                else->false
            })''')
edit(control,"current.value=old.copy(update=ManualUpdatePhase353.CancelledRetained)",
             "current.value=old.copy(update=ManualUpdatePhase353.CancelledRetained,mediaConfirmed=false)")
service="vpn/service/OlcboxVpnService.kt"
edit(service,"YoutubeExperimentControl353.updateSlot368.attach(youtubeDisableOwner366, ::requestYoutubeUpdate)",
'''YoutubeExperimentControl353.updateSlot368.attach(youtubeDisableOwner366, ::requestYoutubeUpdate)
        YoutubeExperimentControl353.enableRunningSlotLab.attach(youtubeDisableOwner366, ::enableYoutubeRunningLab)''')
edit(service,"YoutubeExperimentControl353.updateSlot368.detach(youtubeDisableOwner366)",
'''YoutubeExperimentControl353.updateSlot368.detach(youtubeDisableOwner366)
        YoutubeExperimentControl353.enableRunningSlotLab.detach(youtubeDisableOwner366)''')
edit(service,"    @Synchronized\n    private fun disableYoutube366(stopStartId:Int?=null) {",
'''    // Explicit, owner-bound ON for an already active connection. Do not rely
    // on a HomeScreen selected server snapshot that can silently change.
    @Synchronized
    private fun enableYoutubeRunningLab():Boolean{
        val baseline=baselineStartOptions366
        val reason=when{
            !YoutubeExperimentControl353.ownsDisable366(youtubeDisableOwner366)->"service retired"
            !YoutubeExperimentPrefs353.enabled(this)->"preference disabled"
            !shouldRestartForStartCommand() || !isCallbackRegistered || vpnInterface==null->"no live TUN"
            baseline==null->"baseline unavailable"
            startedBySystem || (Build.VERSION.SDK_INT>=29 && runCatching {isAlwaysOn || isLockdownEnabled}.getOrDefault(true))->"system managed VPN"
            runCatching {android.net.VpnService.prepare(this)!=null}.getOrDefault(true)->"VPN consent/owner unavailable"
            else->null
        }
        if(reason!=null){addLog("YouTube ON not admitted: $reason");return false}
        applyStartOptions(requireNotNull(baseline))
        if(!youtubeRequested)youtubeBudget369.reset()
        youtubeRequested=true
        YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Starting)
        addLog("YouTube ON admitted by live VPN owner")
        startTunnel(isMigration=false,forceFullRestart=true,isRestart=true)
        return true
    }

    @Synchronized
    private fun disableYoutube366(stopStartId:Int?=null) {''')
ui="ui/activities/AndroidMainScreen.kt"
edit(ui,"}else viewModel.restartVpnIfRunning()",
'''}else if(!YoutubeExperimentControl353.enableRunningSlotLab.request()){
                        YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Held)
                        Toast.makeText(context,"Режим YouTube пока не активирован",Toast.LENGTH_SHORT).show()
                    }''')
edit(ui,"lastAppliedEpochMillis=experiment.lastApplied),",
             "lastAppliedEpochMillis=experiment.lastApplied,mediaConfirmed=experiment.mediaConfirmed),")
state="ui/activities/YoutubeExperimentUiState353.kt"
edit(state,"val lastAppliedEpochMillis: Long? = null,",
             "val lastAppliedEpochMillis: Long? = null,\n    val mediaConfirmed:Boolean = false,")
edit(state,'YoutubeLocalModeUi353.LocalWifiActive -> "Подключено"',
'''YoutubeLocalModeUi353.LocalWifiActive ->
                if(state.mediaConfirmed) "Трафик YouTube подтверждён" else "Режим готов · откройте YouTube"''')
edit(state,'YoutubeStrategyUpdateUi353.Applied -> if (state.validAppliedEpochMillis != null)\n            "Подключение проверено" else "Видео не проверено"',
'''YoutubeStrategyUpdateUi353.Applied -> if (state.mediaConfirmed)
            "Трафик YouTube подтверждён" else "Видео не проверено"''')
edit(state,'YoutubeStrategyUpdateUi353.RolledBack -> if (state.validAppliedEpochMillis != null)\n            "Возвращена предыдущая рабочая стратегия" else "Используется встроенная стратегия"',
'''YoutubeStrategyUpdateUi353.RolledBack -> "Возвращены предыдущие настройки"''')
card="ui/activities/YoutubeExperimentSettingsCard353.kt"
edit(card,'''val showState = state.strategyUpdate.busy && !state.togglePending &&
                    state.visibleMode == YoutubeLocalModeUi353.LocalWifiActive''',
'''val showState = !state.togglePending && state.visibleMode == YoutubeLocalModeUi353.LocalWifiActive &&
                    (state.strategyUpdate.busy || state.strategyUpdate==YoutubeStrategyUpdateUi353.FailedRetained ||
                     state.strategyUpdate==YoutubeStrategyUpdateUi353.CancelledRetained ||
                     state.strategyUpdate==YoutubeStrategyUpdateUi353.NoCompatible)''')
print("YT_EXPLICIT_OWNER_AND_TRUTHFUL_STATUS_APPLIED")
