#!/usr/bin/env python3
"""Move the actual VPN service's potentially blocking settings startup off main.
One cancelable command, no poller, no new thread/scheduler and no routing change.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])
s=p.read_text()
def one(a,b):
    global s
    assert s.count(a)==1,(a[:120],s.count(a))
    s=s.replace(a,b,1)
one('import kotlinx.coroutines.runBlocking\n','')
one('    private var startupJob: Job? = null','    @Volatile private var startOptionsJob: Job? = null\n    private var startupJob: Job? = null')
one('''        val options = loadStartOptions(startIntent)
        // Always-on is a VPN by definition: a saved proxy mode never establishes
        // the tun the system is waiting for.
        applyStartOptions(if (bySystem) options.copy(connectionMode = AndroidConnectionMode.Tun) else options)
        youtubeRequested = YoutubeExperimentPrefs353.enabled(this) && !bySystem &&
            !(Build.VERSION.SDK_INT>=29 && runCatching { isAlwaysOn || isLockdownEnabled }.getOrDefault(true))
        val isRestart = shouldRestartForStartCommand()
        // Android's claim lasts the session: a restart the app asks for inside
        // it (another location, an edited app list) is not a first connect again.
        startedBySystem = bySystem || (startedBySystem && isRestart)
        if (isRestart) {
            addLog("Restarting ${activeModeLabel()} for selected location")
        }
        startTunnel(isMigration = false, isRestart = isRestart)''','''        // The YouTube-only, tile and always-on intents omit stored options.
        // DataStore and first SharedPreferences access may block the main looper.
        // Launch a single cancellable command; apply its state on main only after IO.
        startOptionsJob?.cancel()
        startOptionsJob = scope.launch(Dispatchers.Main.immediate) {
            val result = try {
                withTimeoutOrNull(5_000L) {
                    withContext(Dispatchers.IO) {
                        loadStartOptions(startIntent) to YoutubeExperimentPrefs353.enabled(this@OlcboxVpnService)
                    }
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                addLog("VPN start options unavailable: ${error.javaClass.simpleName}")
                null
            }
            coroutineContext.ensureActive()
            if(result==null) {
                addLog("VPN start options not ready; connection not changed")
                if(!shouldRestartForStartCommand()){
                    setStatus(VpnStatus.Error("Connection settings unavailable"))
                    stopSelf(startId)
                }
                return@launch
            }
            val (options, experimentEnabled)=result
            // Android's always-on VPN must always establish a TUN.
            applyStartOptions(if(bySystem)options.copy(connectionMode=AndroidConnectionMode.Tun) else options)
            youtubeRequested = experimentEnabled && !bySystem &&
                !(Build.VERSION.SDK_INT>=29 && runCatching { isAlwaysOn || isLockdownEnabled }.getOrDefault(true))
            val isRestart=shouldRestartForStartCommand()
            startedBySystem=bySystem || (startedBySystem && isRestart)
            if(isRestart)addLog("Restarting ${activeModeLabel()} for selected location")
            startTunnel(isMigration=false,isRestart=isRestart)
        }''')
one('''    private fun loadStartOptions(intent: Intent): StartOptions {
        // Read persisted settings only if a command actually needs a fallback.
        // In-app start supplies every option; Quick Settings and always-on may not.
        // This delegate is local to this synchronous function, so no lock is needed.
        val preferences by lazy(LazyThreadSafetyMode.NONE) {
            runCatching {
                runBlocking { applicationContext.readWithFreshSplitDefaults() }
            }.getOrNull()
        }
''','''    private suspend fun loadStartOptions(intent: Intent): StartOptions {
        // Preserve the no-read fast path for a complete in-app start.
        val needsStored=!intent.hasExtra(OlcboxVpnActions.EXTRA_SOCKS_PORT) ||
            intent.getStringExtra(OlcboxVpnActions.EXTRA_SOCKS_HOST)==null ||
            intent.getStringExtra(OlcboxVpnActions.EXTRA_SOCKS_USERNAME)==null ||
            intent.getStringExtra(OlcboxVpnActions.EXTRA_SOCKS_PASSWORD)==null ||
            intent.getStringExtra(OlcboxVpnActions.EXTRA_SPLIT_TUNNEL_MODE)==null ||
            intent.stringCollectionExtra(OlcboxVpnActions.EXTRA_SPLIT_TUNNEL_PROXY_APPS)==null ||
            intent.stringCollectionExtra(OlcboxVpnActions.EXTRA_SPLIT_TUNNEL_BYPASS_APPS)==null
        // Propagate failure/cancellation rather than silently inventing route settings.
        val preferences=if(needsStored)applicationContext.readWithFreshSplitDefaults() else null
''')
one('''    private fun cleanup(stopService: Boolean = true) {
        youtubeUpdateJob?.cancel()''','''    private fun cleanup(stopService: Boolean = true) {
        startOptionsJob?.cancel()
        startOptionsJob=null
        youtubeUpdateJob?.cancel()''')
one('''        if (status is VpnStatus.Disconnected &&
            vpnInterface == null &&
            !tun2socksToStop &&
            socksProxy == null &&''','''        if (status is VpnStatus.Disconnected &&
            startupJob?.isActive != true &&
            youtubeRuntime == null &&
            vpnInterface == null &&
            !tun2socksToStop &&
            socksProxy == null &&''')
assert 'runBlocking' not in s
assert s.index('startForeground("Protecting your connection")')<s.index('startOptionsJob = scope.launch(Dispatchers.Main.immediate)')
assert s.index('coroutineContext.ensureActive()',s.index('startOptionsJob = scope.launch'))<s.index('applyStartOptions(if(bySystem)')
assert s.index('startOptionsJob?.cancel()',s.index('private fun cleanup'))<s.index('if (cleanupJob?.isActive == true)',s.index('private fun cleanup'))
p.write_text(s)
print('OBHODUS_356_START_OPTIONS_OFF_MAIN_AND_CANCELLATION_SOURCE_PASS')
