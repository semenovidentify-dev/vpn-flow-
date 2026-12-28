#!/usr/bin/env python3
"""36.0.5 compact existing Connections dialog; preserves service and update behavior."""
import pathlib, sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities"
main=root/"AndroidMainScreen.kt"
s=main.read_text()
def replace(old,new):
 global s
 assert s.count(old)==1,(old[:90],s.count(old))
 s=s.replace(old,new,1)
replace("    var appSettingsInitialRoute by remember { mutableStateOf(AppSettingsInitialRoute.Hub) }",
        "    var appSettingsInitialRoute by remember { mutableStateOf(AppSettingsInitialRoute.Hub) }\n    var openConnections365 by rememberSaveable { mutableStateOf(false) }")
replace("""    val routes362=rememberHomeRoutes362 {
        appSettingsInitialRoute = AppSettingsInitialRoute.Hub
        settleSettings(true)
    }""", """    val routes362=rememberHomeRoutes362 {
        appSettingsInitialRoute = AppSettingsInitialRoute.Hub
        openConnections365 = true
        settleSettings(true)
    }""")
replace("""                    onImported = { reloadLocationsAfterImport() },
                    onReserveClick = { reserveOpen341 = true })""",
        """                    onImported = { reloadLocationsAfterImport() },
                    onReserveClick = { reserveOpen341 = true },
                    openInitially = openConnections365,
                    onInitialOpenConsumed = { openConnections365 = false })""")
replace("""    onImported: () -> Unit,
    onReserveClick: () -> Unit
) {""","""    onImported: () -> Unit,
    onReserveClick: () -> Unit,
    openInitially: Boolean = false,
    onInitialOpenConsumed: () -> Unit = {}
) {""")
start=s.index("    val selected = locations.firstOrNull { it.storageId == selectedId } ?: locations.firstOrNull()",s.index("private fun ObhodusSettingsServers("))
end=s.index("    if (locations.isEmpty()) Column(",start)
s=s[:start]+'''    val selected = locations.firstOrNull { it.storageId == selectedId } ?: locations.firstOrNull()
    val awgState365 by org.olcbox.app.vpn.service.engine.AwgControlLab.state.collectAsStateWithLifecycle()
    val rtcState365 by org.olcbox.app.vpn.service.engine.AwgControlLab.rtcState.collectAsStateWithLifecycle()
    val State365 = org.olcbox.app.vpn.service.engine.AwgControlLab.State.Off
    var accountOpen342 by rememberSaveable { mutableStateOf(openInitially) }
    LaunchedEffect(openInitially) {
        if (openInitially) {
            accountOpen342 = true
            onInitialOpenConsumed()
        }
    }
    var wifiConfigured365 by remember { mutableStateOf(false) }
    LaunchedEffect(accountOpen342) {
        wifiConfigured365 = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) {
            org.olcbox.app.vpn.service.engine.AwgLabBackendAccess.backend?.hasProfile(context)==true
        }
    }
    val rtcChoice365 = selected?.config?.takeIf { it.kind == org.olcbox.app.net.LocationKind.Olcrtc }
    val selectedMode365 = rtcChoice365?.let { org.olcbox.app.vpn.ReserveModeLabel344(it) }
    val wifiAvailable365 = remember(wifiConfigured365,awgState365,rtcState365) { org.olcbox.app.vpn.service.engine.AwgControlLab.correctPhysicalNetwork(context,true) }
    val connectionLabel365 = when {
        awgState365 == org.olcbox.app.vpn.service.engine.AwgControlLab.State.Active -> "Wi-Fi · AmneziaWG"
        rtcState365 == org.olcbox.app.vpn.service.engine.AwgControlLab.State.Active ->
            "LTE · " + (OlcboxVpnState.activeLocation?.providerName() ?: "RTC")
        awgState365 == org.olcbox.app.vpn.service.engine.AwgControlLab.State.Starting -> "Wi-Fi · Подключаем…"
        rtcState365 == org.olcbox.app.vpn.service.engine.AwgControlLab.State.Starting -> "LTE · Подключаем…"
        awgState365 == org.olcbox.app.vpn.service.engine.AwgControlLab.State.Held -> "Wi-Fi · Нет связи"
        rtcState365 == org.olcbox.app.vpn.service.engine.AwgControlLab.State.Held -> "LTE · Нет связи"
        wifiConfigured365 && wifiAvailable365 -> "Wi-Fi · AmneziaWG · не подключено"
        selectedMode365 != null -> "LTE · $selectedMode365 · не подключено"
        wifiConfigured365 -> "Wi-Fi · AmneziaWG · не подключено"
        else -> "Ключи LTE и Wi-Fi"
    }
    Row(Modifier.fillMaxWidth().clickable(enabled = enabled && !importing,
        role = Role.Button, onClick = { accountOpen342 = true }).obhodusSettingsRowPadding345(),
        verticalAlignment = Alignment.CenterVertically) {
        androidx.compose.foundation.Image(painterResource(Res.drawable.obhodus_pdf_cat_avatar),
            contentDescription = null, modifier = Modifier.size(40.dp))
        Spacer(Modifier.size(12.dp))
        Column(Modifier.weight(1f)) {
            Text("Подключения", style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                color = scheme.onSurface)
            Text(connectionLabel365, style = MaterialTheme.typography.bodySmall, color = scheme.onSurfaceVariant)
        }
        Spacer(Modifier.size(8.dp))
        Text("Настроить", fontWeight = FontWeight.Medium,
            color = scheme.onSurfaceVariant.copy(alpha = if (enabled && !importing) 1f else .38f))
    }
    if (accountOpen342) {
        androidx.compose.ui.window.Dialog(
            onDismissRequest = { if (!importing) accountOpen342 = false },
            properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)
        ) {
            org.olcbox.app.vpn.EdgeBars344()
            androidx.compose.material3.Surface(modifier = Modifier.fillMaxSize(), color = scheme.background) {
                Column(Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding()
                    .verticalScroll(rememberScrollState()).padding(start = 20.dp, end = 20.dp, bottom = 24.dp)) {
                    org.olcbox.app.ui.components.FlowSettingsDetailHeader(
                        title = "Подключения",
                        onBack = { if (!importing) accountOpen342 = false }
                    )
                    Spacer(Modifier.height(24.dp))
                    Row(
                        Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
                            .background(scheme.surfaceContainerLow).padding(horizontal = 16.dp, vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text("Ключ подключения LTE", modifier = Modifier.weight(1f),
                            style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                            color = scheme.onSurface)
                        androidx.compose.material3.TextButton(
                            onClick = {
                                importing = true
                                if (selected == null) {
                                    viewModel.onPasteFromClipboard(
                                        onComplete = {
                                            importing = false
                                            onImported()
                                            Toast.makeText(context, importedText, Toast.LENGTH_SHORT).show()
                                        },
                                        onError = { message ->
                                            importing = false
                                            Toast.makeText(context, message, Toast.LENGTH_LONG).show()
                                        })
                                } else {
                                    viewModel.onReplaceActiveFromClipboard(
                                        expectedId = selected.storageId,
                                        onComplete = {
                                            importing = false
                                            onImported()
                                            Toast.makeText(context, "Ключ LTE заменён", Toast.LENGTH_SHORT).show()
                                        },
                                        onError = { message ->
                                            importing = false
                                            Toast.makeText(context, message, Toast.LENGTH_LONG).show()
                                        })
                                }
                            }, enabled = enabled && !importing,
                            modifier = Modifier.heightIn(min = 48.dp),
                            colors = androidx.compose.material3.ButtonDefaults.textButtonColors(
                                contentColor = scheme.onSurfaceVariant)
                        ) { Text(if (selected == null) "Добавить" else "Заменить", fontWeight = FontWeight.Medium) }
                    }
                    Spacer(Modifier.height(18.dp))
                    val bundleProfile343 = selected?.config?.normalized()
                    if (bundleProfile343?.bundleKtalkRoom != null) {
                        org.olcbox.app.vpn.BundleChoices343(bundleProfile343, enabled && !importing)
                    } else if (selected?.config?.normalized()?.let(org.olcbox.app.vpn.ReservePlan338::eligible) == true) {
                        androidx.compose.material3.TextButton(
                            onClick = { accountOpen342 = false; onReserveClick() }, enabled = enabled && !importing,
                            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                            colors = androidx.compose.material3.ButtonDefaults.textButtonColors(
                                contentColor = scheme.onSurfaceVariant,
                                containerColor = androidx.compose.ui.graphics.Color.Transparent
                            )
                        ) { Text("Способ подключения", fontWeight = FontWeight.Medium) }
                    }
                    Spacer(Modifier.height(24.dp))
                    AwgSettingsCardLab()
                }
            }
        }
    }
'''+s[end:]
# The older empty-server add row duplicates the same entry point; retain its
# import and list actions in the connection dialog above only.
start=s.index("    if (locations.isEmpty()) Column(",s.index("private fun ObhodusSettingsServers("))
end=s.index("    deletingId?.let",start)
s=s[:start]+s[end:]
s=s.replace("    val State365 = org.olcbox.app.vpn.service.engine.AwgControlLab.State.Off\n","")
main.write_text(s)

sheet=root/"AndroidAppSettingsSheets.kt"
s=sheet.read_text()
replace("            Spacer(Modifier.height(24.dp))\n            AwgSettingsCardLab()\n","")
replace("            AwgSettingsCardLab()\n","")
replace('            Text("RTC по мобильной сети", style = MaterialTheme.typography.bodySmall, color = scheme.onSurfaceVariant)\n','')
replace('stringResource(Res.string.obhodus_pdf_version) + " " + CurrentAppInfo.value.version.removePrefix("v"),',
        'stringResource(Res.string.obhodus_pdf_version) + " " + CurrentAppInfo.value.version.removePrefix("v") +\n                        " · AWG " + org.olcbox.app.awgupdate.AwgEnginePinRc.TAG.removePrefix("v"),')
sheet.write_text(s)

awg=root/"AwgSettingsCardLab.kt"
s=awg.read_text()
# replace only presentation and removing connect controls; retain existing
# bounded import, state gates, and existing signed updater.
s=s[:s.index("@Composable\ninternal fun AwgSettingsCardLab()")]+'''@Composable
internal fun AwgSettingsCardLab(){
 val ctx=LocalContext.current
 val scope=rememberCoroutineScope()
 val scheme=MaterialTheme.colorScheme
 val state by AwgControlLab.state.collectAsState()
 val vpnStatus by OlcboxVpnState.status.collectAsState()
 var profile by remember{mutableStateOf<Boolean?>(null)}
 var busy by remember{mutableStateOf(false)}
 var message by remember{mutableStateOf("")}
 val canEdit=state==AwgControlLab.State.Off && vpnStatus !is VpnStatus.Connecting&&vpnStatus !is VpnStatus.Reconnecting
 LaunchedEffect(Unit){profile=withContext(Dispatchers.IO){AwgLabBackendAccess.backend?.hasProfile(ctx)==true}}
 val import=rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()){uri->
   if(uri!=null&&canEdit&&!busy){
    busy=true;scope.launch{
     try {
      val ok=withContext(Dispatchers.IO){runCatching{
       val data=checkNotNull(ctx.contentResolver.openInputStream(uri)).use{it.readBoundedLab(64*1024)}
       try{checkNotNull(AwgLabBackendAccess.backend).importProfile(ctx,data)}finally{data.fill(0)}
       true
      }.getOrDefault(false)}
      profile=withContext(Dispatchers.IO){AwgLabBackendAccess.backend?.hasProfile(ctx)==true}
      message=if(ok)"Ключ Wi-Fi сохранён" else "Профиль не подходит. Нужен файл .conf AmneziaWG с одним сервером."
     } finally {busy=false}
    }
   }
 }
 Column(verticalArrangement=Arrangement.spacedBy(12.dp)){
  Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(scheme.surfaceContainerLow)){
   Row(Modifier.fillMaxWidth().padding(horizontal=16.dp,vertical=6.dp),
       verticalAlignment=androidx.compose.ui.Alignment.CenterVertically){
    Text("Ключ подключения Wi-Fi",modifier=Modifier.weight(1f),
         style=MaterialTheme.typography.titleMedium.copy(fontWeight=FontWeight.SemiBold),color=scheme.onSurface)
    TextButton(onClick={import.launch(arrayOf("application/octet-stream","text/plain","application/x-wireguard-profile","*/*"))},
        enabled=canEdit&&!busy&&profile!=null,modifier=Modifier.heightIn(min=48.dp),
        colors=ButtonDefaults.textButtonColors(contentColor=scheme.onSurfaceVariant)){
     Text(if(profile==true)"Заменить" else "Добавить",fontWeight=FontWeight.Medium)
    }
   }
   if(profile==false&&!busy)Text("Файл .conf AmneziaWG с одним сервером",
      modifier=Modifier.padding(start=16.dp,end=16.dp,bottom=12.dp),
      style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
   if(!canEdit)Text("Отключите Wi-Fi на главном экране, чтобы изменить ключ.",
      modifier=Modifier.padding(start=16.dp,end=16.dp,bottom=12.dp),
      style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
   if(message.isNotEmpty())Text(message,modifier=Modifier.padding(start=16.dp,end=16.dp,bottom=12.dp),
      style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
  }
  Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(scheme.surfaceContainerLow).padding(horizontal=14.dp,vertical=10.dp),
      verticalArrangement=Arrangement.spacedBy(6.dp)){
   AwgUpdateSectionRc()
  }
 }
}
'''
awg.write_text(s)
print("AWG_RC_365_EXISTING_CONNECTIONS_DIALOG_REORGANIZED")

