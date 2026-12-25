#!/usr/bin/env python3
"""Bind only the existing settings slot to explicit user actions. No main screen redesign."""
import hashlib,sys
from pathlib import Path
def apply(p):
    raw=p.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="91df979f0a0707016137f53e29c1aeeda72648a46d13cafbd1f809c9afac5881"
    s=raw.decode()
    def one(a,b):
        nonlocal s
        assert s.count(a)==1,(a[:120],s.count(a))
        s=s.replace(a,b,1)
    one('import androidx.lifecycle.compose.collectAsStateWithLifecycle','''import androidx.lifecycle.compose.collectAsStateWithLifecycle
import org.olcbox.app.vpn.YoutubeExperimentControl353
import org.olcbox.app.vpn.YoutubeExperimentPrefs353
import org.olcbox.app.vpn.ManualUpdatePhase353
import org.olcbox.app.vpn.SmartConnectionControl334
import org.olcbox.app.vpn.service.OlcboxVpnState''')
    one('    var routerExportUrl by remember { mutableStateOf<String?>(null) }\n    val scope = rememberCoroutineScope()\n','''    var routerExportUrl by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    var youtubeTogglePending by remember { mutableStateOf(false) }
    fun applyYoutubePreference(enabled:Boolean,only:Boolean){
        if(youtubeTogglePending)return
        youtubeTogglePending=true
        scope.launch {
            try{
                val saved=kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO){
                    YoutubeExperimentPrefs353.set(context,enabled)
                }
                if(!saved){
                    Toast.makeText(context,"Не удалось сохранить настройку",Toast.LENGTH_SHORT).show()
                    return@launch
                }
                YoutubeExperimentControl353.syncPreference(context)
                if(enabled) {
                    if(only){
                        if(!YoutubeExperimentControl353.request(context,YoutubeExperimentControl353.ENABLE_ONLY)){
                            kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO){YoutubeExperimentPrefs353.set(context,false)}
                            YoutubeExperimentControl353.syncPreference(context)
                            Toast.makeText(context,"Не удалось запустить VPN",Toast.LENGTH_SHORT).show()
                        }
                    }else viewModel.restartVpnIfRunning()
                }else if(viewModel.state.value.isVpnConnected || viewModel.state.value.isVpnLoading){
                    if(!YoutubeExperimentControl353.request(context,YoutubeExperimentControl353.DISABLE))
                        viewModel.restartVpnIfRunning()
                }
            }finally{youtubeTogglePending=false}
        }
    }
''')
    one('                PendingVpnPermissionAction.Toggle -> viewModel.ToggleVpn()','''                PendingVpnPermissionAction.Toggle -> viewModel.ToggleVpn()
                PendingVpnPermissionAction.YoutubeOnly -> applyYoutubePreference(true,true)''')
    one('    object Toggle : PendingVpnPermissionAction()','    object Toggle : PendingVpnPermissionAction()\n    object YoutubeOnly : PendingVpnPermissionAction()')
    one('''        val homeState by viewModel.state.collectAsStateWithLifecycle()
        val subscriptionSettings''','''        val homeState by viewModel.state.collectAsStateWithLifecycle()
        LaunchedEffect(Unit){YoutubeExperimentControl353.syncPreference(context)}
        val experiment by YoutubeExperimentControl353.state.collectAsStateWithLifecycle()
        val youtubeSystemMode by OlcboxVpnState.systemVpnMode.collectAsStateWithLifecycle()
        val systemManaged=youtubeSystemMode?.alwaysOn==true || youtubeSystemMode?.lockdown==true
        val otherVpn=remember(homeState.isVpnConnected,homeState.isVpnLoading){
            !homeState.isVpnConnected && SmartConnectionControl334.otherVpnVisible340(context)
        }
        val youtubeBinding=YoutubeExperimentSettingsBinding353(
            YoutubeExperimentUiState353(enabled=experiment.enabled,
                mode=if(systemManaged && experiment.enabled)YoutubeLocalModeUi353.Unavailable else when(experiment.mode){
                    YoutubeExperimentControl353.Mode.Disabled->YoutubeLocalModeUi353.Disabled
                    YoutubeExperimentControl353.Mode.Starting->YoutubeLocalModeUi353.Starting
                    YoutubeExperimentControl353.Mode.LocalWifi->YoutubeLocalModeUi353.LocalWifiActive
                    YoutubeExperimentControl353.Mode.StandardRtc->YoutubeLocalModeUi353.StandardVpn
                    YoutubeExperimentControl353.Mode.Held->YoutubeLocalModeUi353.Held
                    YoutubeExperimentControl353.Mode.Unavailable->YoutubeLocalModeUi353.Unavailable
                },
                togglePending=youtubeTogglePending,canEnable=!otherVpn && !systemManaged && !homeState.isVpnLoading,
                canUpdateOnCurrentNetwork=!systemManaged && experiment.mode==YoutubeExperimentControl353.Mode.LocalWifi,
                strategyUpdate=when(experiment.update){
                    ManualUpdatePhase353.Fetching->YoutubeStrategyUpdateUi353.Fetching
                    ManualUpdatePhase353.Testing->YoutubeStrategyUpdateUi353.Testing
                    ManualUpdatePhase353.Applied->YoutubeStrategyUpdateUi353.Applied
                    ManualUpdatePhase353.NoCompatible->YoutubeStrategyUpdateUi353.NoCompatible
                    ManualUpdatePhase353.FailedRetained->YoutubeStrategyUpdateUi353.FailedRetained
                    ManualUpdatePhase353.CancelledRetained->YoutubeStrategyUpdateUi353.CancelledRetained
                    null->YoutubeStrategyUpdateUi353.NotUpdated
                },
                lastAppliedEpochMillis=experiment.lastApplied),
            onEnabledChange={ on ->
                if(on && !homeState.isVpnConnected){
                    if(SmartConnectionControl334.otherVpnVisible340(context)){
                        Toast.makeText(context,"Другой VPN активен",Toast.LENGTH_SHORT).show()
                    }else{
                        val prepare=VpnService.prepare(context)
                        if(prepare!=null){
                            pendingVpnAction.value=PendingVpnPermissionAction.YoutubeOnly
                            vpnRequestLauncher.launch(prepare)
                        }else applyYoutubePreference(true,true)
                    }
                }else applyYoutubePreference(on,false)
            },
            onUpdateStrategies={
                if(YoutubeExperimentControl353.request(context,YoutubeExperimentControl353.UPDATE)){
                    // Explicit user action starts the official app for real
                    // media-flow evidence. No accessibility/usage permission.
                    val launch=context.packageManager.getLaunchIntentForPackage("com.google.android.youtube")
                    if(launch!=null)runCatching{context.startActivity(launch)}
                }else Toast.makeText(context,"Не удалось начать проверку",Toast.LENGTH_SHORT).show()
            })
        val subscriptionSettings''')
    one('''                vpnManager.setSplitTunnelApps(list, packages)
                markSplitTunnelChanged()
            }
        )''','''                vpnManager.setSplitTunnelApps(list, packages)
                markSplitTunnelChanged()
            },
            youtubeSettings=youtubeBinding
        )''')
    p.write_text(s)
    print("EXPLICIT YOUTUBE SETTINGS BOUND TO SERVICE (SOURCE ONLY)")
if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    apply(Path(sys.argv[1]))
