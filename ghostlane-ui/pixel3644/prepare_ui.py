#!/usr/bin/env python3
"""344: compact tappable account, shared mode subtitle, edge-to-edge back,
adaptive settings dismissal, and copy/save-only journal."""
from pathlib import Path
import re,sys
ROOT=Path(sys.argv[1]).resolve()
ANDROID=ROOT/"sharedUI/src/androidMain/kotlin/org/olcbox/app"
def one(s,a,b):
    assert s.count(a)==1,(a[:180],s.count(a))
    return s.replace(a,b,1)
def imp(s,name):
    line = "import "+name+"\n"
    if line in s: return s
    at=s.index("\n",s.index("package "))+1
    return s[:at]+line+s[at:]

p=ANDROID/"vpn/ReserveSettings338.kt"
s=p.read_text()
s=imp(s,"androidx.compose.ui.platform.LocalView")
s=imp(s,"androidx.compose.ui.window.DialogWindowProvider")
s=one(s,"expanded: Boolean, onOpen: () -> Unit, onClose: () -> Unit) {",
    "expanded: Boolean, onOpen: () -> Unit, onClose: () -> Unit, showRow: Boolean = true) {")
a=s.index("    Row(\n        Modifier.fillMaxWidth().clickable")
s=s[:a]+s[a:].replace("    Row(\n        Modifier.fillMaxWidth().clickable","    if (showRow) Row(\n        Modifier.fillMaxWidth().clickable",1)
s=one(s,"properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = true)) {",
    "properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {\n        EdgeBars344()")
s=one(s,"Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp),",
    "Column(Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 6.dp),")
s=one(s,'Icon(ObhodusPdfIcons.Close, "Закрыть", tint = scheme.onSurface, modifier = Modifier.size(24.dp))',
    'Icon(ObhodusPdfIcons.Back, "Назад", tint = scheme.onSurface, modifier = Modifier.size(24.dp))')
s+='''
/** Root mode subtitle reads the same account preferences as the radio controls. */
@Composable
internal fun ReserveModeLabel344(base: LocationConfig): String {
    val profile = remember(base) { base.normalized() }
    if (!ReservePlan338.eligible(profile)) return when (profile.bypassProvider) {
        ReservePlan338.TALK -> "Контур.Толк"
        else -> profile.providerName()
    }
    val context = LocalContext.current
    val store = remember(context, profile) { ReserveSettings338(context, profile) }
    var mode by remember(store) { mutableStateOf(store.mode) }
    var rooms by remember(store) { mutableStateOf(store.rooms()) }
    DisposableEffect(store) {
        val remove = store.listen { mode = store.mode; rooms = store.rooms() }
        onDispose { remove() }
    }
    return if (rooms.isEmpty()) "МТС Линк" else transportTitles.getValue(mode)
}

/** The detail surface itself paints through transparent system bars. No
 * grey scrim/dim band and no change to the Activity window behind it. */
@Composable
internal fun EdgeBars344() {
    val view = LocalView.current
    val window = (view.parent as? DialogWindowProvider)?.window
    val light = MaterialTheme.colorScheme.background.luminance() > .5f
    SideEffect {
        if (window != null) {
            androidx.core.view.WindowCompat.setDecorFitsSystemWindows(window, false)
            window.setDimAmount(0f)
            window.setBackgroundDrawable(android.graphics.drawable.ColorDrawable(android.graphics.Color.TRANSPARENT))
            @Suppress("DEPRECATION")
            window.statusBarColor = android.graphics.Color.TRANSPARENT
            @Suppress("DEPRECATION")
            window.navigationBarColor = android.graphics.Color.TRANSPARENT
            if (android.os.Build.VERSION.SDK_INT >= 29) {
                window.isStatusBarContrastEnforced = false
                window.isNavigationBarContrastEnforced = false
            }
            val controller = androidx.core.view.WindowCompat.getInsetsController(window, view)
            controller.isAppearanceLightStatusBars = light
            controller.isAppearanceLightNavigationBars = light
        }
    }
}
'''
p.write_text(s)

p=ANDROID/"ui/activities/AndroidMainScreen.kt"
s=p.read_text()
for name in ("androidx.compose.foundation.layout.statusBarsPadding", "androidx.compose.foundation.layout.navigationBarsPadding",
             "androidx.compose.foundation.layout.offset"):
    if "import androidx.compose.foundation.layout.*\n" not in s: s=imp(s,name)
# The root account row owns exactly one action; the sibling toggle is outside it.
a=s.index("    if (selected != null) {",s.index("private fun ObhodusSettingsServers("))
b=s.index("    if (selected != null && accountOpen342)",a)
part=s[a:b]
part=one(part,"Row(Modifier.fillMaxWidth().padding",
    """Row(Modifier.fillMaxWidth().clickable(enabled = enabled && !importing,
            role = Role.Button, onClick = { accountOpen342 = true }).padding""")
part=one(part,"                    maxLines = 1, overflow = TextOverflow.Ellipsis)",
    """                    maxLines = 1, overflow = TextOverflow.Ellipsis)
                selected.config?.let { profile ->
                    Text(org.olcbox.app.vpn.ReserveModeLabel344(profile),
                        style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant)
                }""")
c=part.index("            androidx.compose.material3.TextButton(")
d=part.index('Text("Настроить", fontWeight = FontWeight.Medium) }',c)+len('Text("Настроить", fontWeight = FontWeight.Medium) }')
part=part[:c]+'''            Text("Настроить", fontWeight = FontWeight.Medium,
                color = scheme.onSurfaceVariant.copy(alpha = if (enabled && !importing) 1f else .38f))'''+part[d:]
s=s[:a]+part+s[b:]
s=one(s,"reserveOpen341, { reserveOpen341 = true }, { reserveOpen341 = false })",
    "reserveOpen341, { reserveOpen341 = true }, { reserveOpen341 = false }, showRow = false)")
# Downward gesture is only accepted at the top of the root settings screen.
# Nested route/content scroll and dialogs keep normal back/scroll behavior.
s=one(s,"if (opening || !canCloseSettings) return@awaitEachGesture",
    "if (opening || !canCloseSettings || !settingsDismissFromContent.value) return@awaitEachGesture")
# Match the same inset/title grid as the root; back in the same trailing slot.
s=one(s,"properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = true)",
    "properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)")
s=one(s,"            androidx.compose.material3.Surface(modifier = Modifier.fillMaxSize(), color = scheme.background) {\n                Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp),\n                    verticalArrangement = Arrangement.spacedBy(16.dp)) {",
    """            org.olcbox.app.vpn.EdgeBars344()
            androidx.compose.material3.Surface(modifier = Modifier.fillMaxSize(), color = scheme.background) {
                Column(Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding()
                    .verticalScroll(rememberScrollState()).padding(start = 20.dp, end = 20.dp, top = 6.dp, bottom = 24.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)) {""")
s=one(s,'IconButton(onClick = { accountOpen342 = false }, enabled = !importing, modifier = Modifier.size(48.dp)) {\n                            Icon(org.olcbox.app.ui.icons.ObhodusPdfIcons.Close, "Закрыть подключение",',
    'IconButton(onClick = { accountOpen342 = false }, enabled = !importing, modifier = Modifier.offset(x = 4.dp).size(56.dp)) {\n                            Icon(org.olcbox.app.ui.icons.ObhodusPdfIcons.Back, "Назад",')
# Remove only the journal share route. The model's export APIs and redaction remain.
s=one(s,'''            onShareDiagnosticReport = {
                val notify: (String) -> Unit = { message ->
                    android.widget.Toast.makeText(context, message, android.widget.Toast.LENGTH_SHORT).show()
                }
                viewModel.onShareLogs(notify, notify)
            },
''',"")
p.write_text(s)

p=ANDROID/"ui/activities/AndroidAppSettingsSheets.kt"
s=p.read_text()
# Scroll remains measurable for smaller screens/large fonts, but has no drag
# consumer on a normal fitted screen. At top a downward drag dismisses; away
# from top it scrolls the content back.
s=one(s,"    LaunchedEffect(route) {\n        onSharedTitleVisibilityChanged(",
    """    var rootAtTop344 by remember { mutableStateOf(true) }
    LaunchedEffect(route, rootAtTop344) {
        onSharedTitleVisibilityChanged(""")
s=one(s,"            route == AppSettingsRoute.Hub || route == AppSettingsRoute.ConnectionSettings",
    "            route == AppSettingsRoute.Hub || (route == AppSettingsRoute.ConnectionSettings && rootAtTop344)")
s=one(s,"                        reserveContent = reserveContent,",
    "                        reserveContent = reserveContent,\n                        onRootScrollTopChanged = { rootAtTop344 = it },")
a=s.index("private fun ConnectionSettingsContent(")
b=s.index("\n) {",a)
part=one(s[a:b],"    reserveContent: @Composable () -> Unit,","    reserveContent: @Composable () -> Unit,\n    onRootScrollTopChanged: (Boolean) -> Unit,")
s=s[:a]+part+s[b:]
s=one(s,"        val viewport = maxHeight\n        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).heightIn(min = viewport)",
    """        val viewport = maxHeight
        val rootScroll344 = rememberScrollState()
        LaunchedEffect(rootScroll344.value) { onRootScrollTopChanged(rootScroll344.value == 0) }
        Column(Modifier.fillMaxWidth().verticalScroll(rootScroll344, enabled = rootScroll344.maxValue > 0).heightIn(min = viewport)""")
# reserveContent is a zero-layout host for the legacy method detail; no duplicate row.

s=one(s,"    onShareDiagnosticReport: () -> Unit,\n","")
s=one(s,"                        onShare = onShareDiagnosticReport,\n","")
a=s.index("private fun ObhodusErrorJournal(")
b=s.index("\n}",a)+2
part=s[a:b]
part=one(part,"    onShare: () -> Unit,\n","")
part=one(part,'''        Text(stringResource(Res.string.obhodus_error_journal_privacy),
            color = scheme.onSurfaceVariant, style = MaterialTheme.typography.bodySmall)
        Spacer(Modifier.height(12.dp))
''',"")
part=one(part,'''        androidx.compose.foundation.layout.Row(Modifier.fillMaxWidth()) {
            TextButton(onClick = onShare, modifier = Modifier.weight(1f).heightIn(min = 48.dp)) {
                Text(stringResource(Res.string.action_share), color = scheme.onSurface)
            }
            TextButton(onClick = { saveLauncher.launch("obhodus-report.txt") },
                modifier = Modifier.weight(1f).heightIn(min = 48.dp)) {
                Text(stringResource(Res.string.action_save), color = scheme.onSurface)
            }
        }''','''        TextButton(onClick = { saveLauncher.launch("obhodus-report.txt") },
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
            Text(stringResource(Res.string.action_save), color = scheme.onSurface)
        }''')
s=s[:a]+part+s[b:]
p.write_text(s)
for lang,old,new in [("values","Copy report","Copy"),("values-ru","Скопировать журнал","Скопировать"),("values-zh","复制报告","复制"),("values-fa","کپی گزارش","کپی")]:
    p=ROOT/"sharedUI/src/commonMain/composeResources"/lang/"strings.xml"
    s=one(p.read_text(),'<string name="obhodus_journal_copy">'+old+'</string>',
        '<string name="obhodus_journal_copy">'+new+'</string>')
    p.write_text(s)
print("OBHODUS_344_UI_SOURCE PASS")
