#!/usr/bin/env python3
"""Presentation-only Obhodus overlay, applied after the pinned V35.6 UI.
Approved contours traced from the supplied 724x724 images at 320px.
No network/service/settings-store edits. Fail closed on changed anchors."""
from pathlib import Path
import json
import re
import sys
import xml.etree.ElementTree as ET
import hashlib

root = Path(sys.argv[1])
ui = "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/"
android = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/"
resources = "sharedUI/src/commonMain/composeResources/"
res = "androidApp/src/main/res/"
changed = set()
def read(p):
    return (root / p).read_text()
def write(p, s):
    f = root / p
    if f.exists() and f.read_text() == s:
        return
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(s)
    changed.add(p)
def one(s, old, new):
    if s.count(old) != 1:
        raise SystemExit("Obhodus anchor count mismatch: " + repr(old[:180]) + " count=" + str(s.count(old)))
    return s.replace(old, new, 1)
def imports(s, names):
    p = s.index("\n", s.index("package "))
    return s[:p+1] + "".join("import "+n+"\n" for n in names if "import "+n+"\n" not in s) + s[p+1:]
def replace_function(s, name, following, body):
    start = s.index("private fun "+name+"(")
    match = re.search(r"(?m)^}\s*$", s[start:])
    if match is None:
        raise SystemExit("Missing top-level closing brace for " + name)
    end = start + match.end()
    return s[:start] + body.rstrip() + "\n\n" + s[end:].lstrip("\n")

# The light primary is a readable dark olive; lime is the action container,
# never small text on white. Dark primary is the approved lime.
palette = '''package org.olcbox.app.ui.theme

import androidx.compose.material3.lightColorScheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.ui.graphics.Color

internal val ObhodusLime = Color(0xFFC6FF4D)
internal val ObhodusLavender = Color(0xFFE8E6FF)
internal val ObhodusInk = Color(0xFF111318)

internal val ObhodusLight = lightColorScheme(
    primary = Color(0xFF405800), onPrimary = Color.White,
    primaryContainer = ObhodusLime, onPrimaryContainer = ObhodusInk,
    inversePrimary = ObhodusLime,
    secondary = Color(0xFF55516E), onSecondary = Color.White,
    secondaryContainer = ObhodusLavender, onSecondaryContainer = ObhodusInk,
    tertiary = Color(0xFF615D7A), onTertiary = Color.White,
    tertiaryContainer = ObhodusLavender, onTertiaryContainer = ObhodusInk,
    background = Color(0xFFF5F5F4), onBackground = ObhodusInk,
    surface = Color(0xFFF5F5F4), onSurface = ObhodusInk,
    surfaceVariant = Color(0xFFE8E8E6), onSurfaceVariant = Color(0xFF53545B),
    surfaceTint = Color(0xFF405800), inverseSurface = ObhodusInk,
    inverseOnSurface = Color.White,
    surfaceBright = Color.White, surfaceDim = Color(0xFFDEDEDC),
    surfaceContainerLowest = Color.White, surfaceContainerLow = Color.White,
    surfaceContainer = Color(0xFFEEEEEC), surfaceContainerHigh = Color(0xFFE8E8E6),
    surfaceContainerHighest = Color(0xFFE1E2E0),
    outline = Color(0xFF74757A), outlineVariant = Color(0xFFD4D5D2),
    error = Color(0xFFB3261E), onError = Color.White,
    errorContainer = Color(0xFFFCE4E0), onErrorContainer = Color(0xFF410002),
    scrim = Color.Black
)

internal val ObhodusDark = darkColorScheme(
    primary = ObhodusLime, onPrimary = ObhodusInk,
    primaryContainer = ObhodusLime, onPrimaryContainer = ObhodusInk,
    inversePrimary = Color(0xFF405800),
    secondary = ObhodusLavender, onSecondary = ObhodusInk,
    secondaryContainer = Color(0xFF37334D), onSecondaryContainer = ObhodusLavender,
    tertiary = ObhodusLavender, onTertiary = ObhodusInk,
    tertiaryContainer = Color(0xFF37334D), onTertiaryContainer = ObhodusLavender,
    background = ObhodusInk, onBackground = Color(0xFFF5F5F4),
    surface = ObhodusInk, onSurface = Color(0xFFF5F5F4),
    surfaceVariant = Color(0xFF30323A), onSurfaceVariant = Color(0xFFC5C6CC),
    surfaceTint = ObhodusLime, inverseSurface = Color(0xFFF5F5F4),
    inverseOnSurface = ObhodusInk,
    surfaceBright = Color(0xFF383A40), surfaceDim = ObhodusInk,
    surfaceContainerLowest = Color(0xFF0C0D10), surfaceContainerLow = Color(0xFF1B1D22),
    surfaceContainer = Color(0xFF22242A), surfaceContainerHigh = Color(0xFF2A2C33),
    surfaceContainerHighest = Color(0xFF34363D),
    outline = Color(0xFF94959D), outlineVariant = Color(0xFF41434B),
    error = Color(0xFFFFB4AB), onError = Color(0xFF690005),
    errorContainer = Color(0xFF93000A), onErrorContainer = Color(0xFFFFDAD6),
    scrim = Color.Black
)
'''
write(ui+"theme/ObhodusColors.kt", palette)
p = android+"theme/Theme.android.kt"
s = read(p)
start = s.index("    val context = LocalContext.current")
end = s.index("    val darkState", start)
s = s[:start] + "    val scheme = if (dark) ObhodusDark else ObhodusLight\n" + s[end:]
for n in ["android.os.Build","androidx.compose.material3.dynamicDarkColorScheme","androidx.compose.material3.dynamicLightColorScheme","androidx.compose.ui.platform.LocalConfiguration","androidx.compose.ui.platform.LocalContext"]:
    s = s.replace("import "+n+"\n","")
s = s.replace("V31 experimental Android build: always follow system appearance.", "Obhodus: follow system dark mode, never wallpaper colors.")
assert "dynamicLightColorScheme" not in s and "dynamicDarkColorScheme" not in s
write(p,s)

# Read-only presentation bit: Stopping was previously collapsed into the
# disconnected state. Do not alter action availability or any network state.
p=ui+"features/home/HomeScreenModel.kt"
s=read(p)
s=one(s,"    val heldForPick: Boolean = false\n) {","    val heldForPick: Boolean = false,\n    val presentationStopping: Boolean = false\n) {")
start=s.index("fun applying(status: VpnStatus,")
end=s.index("\n    }\n}",start)
s=s[:end]+s[end:].replace("\n    }\n}","\n    }.copy(presentationStopping = status == VpnStatus.Stopping)\n}",1)
write(p,s)
p=ui+"features/home/HomeScreen.kt"
s=read(p)
s=one(s,"            isBusy = state.isVpnLoading,","            isBusy = state.isVpnLoading,\n            presentationStopping = state.presentationStopping,\n            presentationFailure = state.failure != null,")
write(p,s)
p=ui+"features/home/HomeScreenContent.kt"
s=read(p)
s=imports(s,[
    "androidx.compose.runtime.saveable.rememberSaveable",
    "androidx.compose.foundation.clickable",
    "androidx.compose.foundation.interaction.MutableInteractionSource",
    "androidx.compose.ui.semantics.Role",
    "androidx.compose.ui.semantics.semantics",
    "androidx.compose.ui.semantics.stateDescription",
    "androidx.compose.foundation.Image",
    "androidx.compose.ui.layout.ContentScale",
    "org.jetbrains.compose.resources.painterResource",
    "multiplatform_app.sharedui.generated.resources.obhodus_connected",
    "multiplatform_app.sharedui.generated.resources.obhodus_disconnected",
    *["multiplatform_app.sharedui.generated.resources."+n for n in [
        "obhodus_on","obhodus_off","obhodus_starting","obhodus_stopping","obhodus_failed",
        "obhodus_reconnecting","obhodus_technical_stopping","obhodus_technical_reconnecting","obhodus_setup"]],
    "multiplatform_app.sharedui.generated.resources.obhodus_setup_art",
    "multiplatform_app.sharedui.generated.resources.settings_title",
    "org.olcbox.app.ui.theme.ObhodusLime","org.olcbox.app.ui.theme.ObhodusLavender","org.olcbox.app.ui.theme.ObhodusInk"
])
s=one(s,"    val secondaryAction: PkAction? = null\n)","    val secondaryAction: PkAction? = null,\n    val presentationStopping: Boolean = false,\n    val presentationFailure: Boolean = false\n)")
start=s.index("private fun FlowHome(")
end=s.index("private fun FlowSessionStatus(",start)
home=s[start:end]
a=home.index("    val status = when {")
b=home.index("\n    Scaffold(",a)
home=home[:a]+'''    val phase = obhodusPhase(chrome.isActive, chrome.isBusy,
        chrome.presentationStopping, chrome.presentationFailure)
    val status = if (empty) stringResource(Res.string.obhodus_setup) else when (phase) {
        ObhodusPhase.Connected -> stringResource(Res.string.obhodus_on)
        ObhodusPhase.Connecting -> stringResource(Res.string.obhodus_starting)
        ObhodusPhase.Reconnecting -> stringResource(Res.string.obhodus_reconnecting)
        ObhodusPhase.Stopping -> stringResource(Res.string.obhodus_stopping)
        ObhodusPhase.Failed -> stringResource(Res.string.obhodus_failed)
        ObhodusPhase.Disconnected -> stringResource(Res.string.obhodus_off)
    }
    val technical = if (empty) stringResource(Res.string.obhodus_setup) else when (phase) {
        ObhodusPhase.Connected -> stringResource(Res.string.status_connected)
        ObhodusPhase.Connecting -> stringResource(Res.string.status_connecting)
        ObhodusPhase.Reconnecting -> stringResource(Res.string.obhodus_technical_reconnecting)
        ObhodusPhase.Stopping -> stringResource(Res.string.obhodus_technical_stopping)
        else -> stringResource(Res.string.status_not_connected)
    }.replaceFirstChar { it.titlecase() }
    val connected = phase == ObhodusPhase.Connected
    val motionSession = remember { ObhodusMotionSession(phase) }
    var lastMotion by rememberSaveable { mutableStateOf(-1) }
    var motionRevision by remember { mutableStateOf(0) }
''' +home[b:]
# Keep original callbacks, selection rules, notices, server layout and scroll.
a=home.index("                    if (!empty) {")
b=home.index("                    if (blocked) {",a)
segment=home[a:b]
assert "FlowPowerButton(" in segment and "callbacks.onActionClick()" in segment
assert "if (empty) callbacks.onAddClick()" in segment
assert "serverScrollScope.launch { scrollState.animateScrollTo(scrollState.maxValue) }" in segment
home=home[:a]+'''                    val onPrimaryAction: () -> Unit = {
                        if (empty) callbacks.onAddClick()
                        else if (choose) {
                            if (chrome.showAppSettingsButton) callbacks.onSettingsClick()
                            else serverScrollScope.launch { scrollState.animateScrollTo(scrollState.maxValue) }
                        } else {
                            if (!empty && !blocked && !busy &&
                                (phase == ObhodusPhase.Disconnected || phase == ObhodusPhase.Failed)) {
                                lastMotion = motionSession.begin(lastMotion)
                                motionRevision++
                            } else if (phase == ObhodusPhase.Connecting || phase == ObhodusPhase.Reconnecting) {
                                motionSession.cancel()
                                motionRevision++
                            }
                            callbacks.onActionClick()
                        }
                    }
                    val artworkModifier = Modifier.size(buttonSize + 22.dp)
                        .semantics { stateDescription = technical }
                        .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null,
                            enabled = !blocked, onClickLabel = label, role = Role.Button, onClick = onPrimaryAction)
                    if (empty) {
                        Image(painterResource(Res.drawable.obhodus_setup_art), contentDescription = null,
                            modifier = artworkModifier, contentScale = ContentScale.Fit)
                    } else {
                        ObhodusArtwork(phase = phase, session = motionSession, revision = motionRevision,
                            modifier = artworkModifier)
                    }
                    Spacer(Modifier.height(18.dp))
                    FlowSessionStatus(status, connected, chrome.statusValue,
                        failed = phase == ObhodusPhase.Failed)
                    Spacer(Modifier.height(16.dp))
                    FlowPowerButton(label, busy, connected, !blocked, onClick = onPrimaryAction)
''' +home[b:]
# Android moves server controls to settings. Other hosts retain their existing list.
home=one(home,"verticalArrangement = Arrangement.SpaceBetween",
    "verticalArrangement = if (chrome.showAppSettingsButton) Arrangement.Center else Arrangement.SpaceBetween")
home=one(home,"                Spacer(Modifier.height(14.dp))","                if (!chrome.showAppSettingsButton) Spacer(Modifier.height(14.dp))")
home=one(home,"                Column(Modifier.fillMaxWidth().widthIn(max = 440.dp), horizontalAlignment = Alignment.CenterHorizontally) {",
    "                if (!chrome.showAppSettingsButton) Column(Modifier.fillMaxWidth().widthIn(max = 440.dp), horizontalAlignment = Alignment.CenterHorizontally) {")
home=one(home,".offset(y = with(LocalDensity.current) { (-10).toDp() })","")
# The Android root owns a single shared settings title, outside both moving screens.
# Reserve the bottom inset without painting a separate control.
home=home.replace('text = "VPN Flow"', 'text = "Обходус"')
s=s[:start]+home+s[end:]
s=replace_function(s,"FlowSessionStatus","\n/**",'''private fun FlowSessionStatus(
    status: String, active: Boolean, value: () -> String, failed: Boolean
) {
    val scheme = MaterialTheme.colorScheme
    Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
        Text(status, modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Center,
            style = MaterialTheme.typography.headlineSmall.copy(fontWeight = FontWeight.SemiBold),
            color = if (failed) scheme.error else scheme.onSurface)
        // Reserve an identical text line in every phase. Only the timer changes.
        Spacer(Modifier.height(6.dp))
        Text(if (active) value() else " ", style = MaterialTheme.typography.titleMedium,
            color = scheme.onSurface, maxLines = 1)
    }
}
''')
s=replace_function(s,"FlowPowerButton","\n/**",'''private fun FlowPowerButton(
    label: String, busy: Boolean, active: Boolean, enabled: Boolean, onClick: () -> Unit
) {
    androidx.compose.material3.Button(
        onClick = onClick, enabled = enabled,
        modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp),
        shape = RoundedCornerShape(28.dp),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 24.dp, vertical = 16.dp),
        colors = androidx.compose.material3.ButtonDefaults.buttonColors(
            containerColor = if (active) ObhodusLavender else ObhodusLime,
            contentColor = ObhodusInk
        )
    ) {
        if (busy && LocalFlowHomeVisible.current) {
            CircularProgressIndicator(modifier = Modifier.size(20.dp), color = ObhodusInk, strokeWidth = 2.dp)
            Spacer(Modifier.size(10.dp))
        }
        Text(label.replaceFirstChar { it.titlecase() }, textAlign = TextAlign.Center,
            style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold))
    }
}
''')
assert 'callbacks.onActionClick()' in s
# Remove only unused old art resource imports.
for n in [
    "multiplatform_app.sharedui.generated.resources.obhodus_connected",
    "multiplatform_app.sharedui.generated.resources.obhodus_disconnected"
]:
    s=s.replace("import "+n+"\n","")
write(p,s)
# Single bounded presentation slot. Await approved animation assets before
# choosing their renderer or adding dependencies. Static vector fallback is
# always available; the artwork never owns a connection callback.
motion_dir=Path(__file__).parent/"motion"
for name in ["ObhodusArtwork.kt","ObhodusMotion.kt"]:
    write(ui+"features/home/"+name,(motion_dir/name).read_text())
write("sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/features/home/ObhodusMotionTest.kt",(motion_dir/"ObhodusMotionTest.kt").read_text())
write(ui+"features/home/ObhodusPhase.kt",'''package org.olcbox.app.ui.features.home

internal enum class ObhodusPhase { Disconnected, Connecting, Reconnecting, Connected, Stopping, Failed }

internal fun obhodusPhase(active: Boolean, busy: Boolean, stopping: Boolean, failure: Boolean): ObhodusPhase =
    when {
        stopping -> ObhodusPhase.Stopping
        active && busy -> ObhodusPhase.Reconnecting
        busy -> ObhodusPhase.Connecting
        active -> ObhodusPhase.Connected
        failure -> ObhodusPhase.Failed
        else -> ObhodusPhase.Disconnected
    }
''')
# Add state-priority tests without requiring changes to transport or action callbacks.
write("sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/features/home/ObhodusPhaseTest.kt",'''package org.olcbox.app.ui.features.home

import kotlin.test.Test
import kotlin.test.assertEquals

class ObhodusPhaseTest {
    @Test fun onlyConfirmedNonBusyConnectionShowsSuccess() {
        for (active in listOf(false, true)) for (busy in listOf(false, true))
            for (stopping in listOf(false, true)) for (failure in listOf(false, true)) {
                val phase = obhodusPhase(active, busy, stopping, failure)
                assertEquals(active && !busy && !stopping, phase == ObhodusPhase.Connected)
            }
    }
    @Test fun reconnectAndStopTakePriorityOverPreviousSuccess() {
        assertEquals(ObhodusPhase.Reconnecting, obhodusPhase(true, true, false, false))
        assertEquals(ObhodusPhase.Stopping, obhodusPhase(true, true, true, false))
        assertEquals(ObhodusPhase.Failed, obhodusPhase(false, false, false, true))
        assertEquals(ObhodusPhase.Disconnected, obhodusPhase(false, false, false, false))
    }
}
''')
# Keep actual state strings technical, brand copy is separate.
labels = {
    "values": {"obhodus_on":"Outside censorship","obhodus_off":"Censorship is on","obhodus_starting":"Lifting censorship…","obhodus_stopping":"Disconnecting…","obhodus_failed":"Couldn't connect","obhodus_reconnecting":"Restoring the connection…","obhodus_technical_stopping":"Disconnecting","obhodus_technical_reconnecting":"Reconnecting",
               "flow_connect":"Unblock","flow_disconnect":"Disconnect","settings_routing":"Bypass routes","split_tunneling":"Selective bypass","split_tunneling_title":"Selective bypass","flow_notifications_title":"Notifications","flow_notifications_summary":"Connection status notifications","obhodus_routes_summary":"Manage traffic routes.","obhodus_apps_summary":"Choose which apps use Obhodus."},
    "values-ru":{"obhodus_on":"Вне цензуры","obhodus_off":"Цензура включена","obhodus_starting":"Снимаем цензуру…","obhodus_stopping":"Отключаем обход…","obhodus_failed":"Обход не удался","obhodus_reconnecting":"Восстанавливаем обход…","obhodus_technical_stopping":"Отключение","obhodus_technical_reconnecting":"Переподключение",
                 "flow_connect":"Разблокировать","flow_disconnect":"Отключить","settings_routing":"Пути обхода","split_tunneling":"Выборочный обход","split_tunneling_title":"Выборочный обход","flow_notifications_title":"Извещения","flow_notifications_summary":"Уведомления о состоянии подключения.","obhodus_routes_summary":"Управление маршрутами трафика.","obhodus_apps_summary":"Выберите, какие приложения используют Обходус.",
                 "split_choose_bypassing":"Выберите приложения, которые работают без VPN",
                 "split_choose_using":"Выберите приложения, которые используют VPN",
                 "routing_global_title":"Весь трафик через VPN",
                 "routing_global_summary":"Кроме заданных исключений.",
                 "routing_russia_summary":"Российские сайты и локальная сеть — напрямую, остальное через VPN.",
                 "routing_blocked_title":"Только заблокированное",
                 "routing_blocked_summary":"Заблокированные сайты — через VPN. Для olcRTC этот режим не ограничивает трафик."}
}
# The complete resource catalog must be present in every shipped language.
labels["values-zh"] = {
    "obhodus_on":"畅通无阻","obhodus_off":"审查已启用",
    "obhodus_starting":"正在解除审查…","obhodus_stopping":"正在断开连接…",
    "obhodus_failed":"连接失败","obhodus_reconnecting":"正在恢复连接…",
    "obhodus_technical_stopping":"正在断开","obhodus_technical_reconnecting":"正在重新连接",
    "obhodus_routes_summary":"管理流量路由。","obhodus_apps_summary":"选择使用 Обходус 的应用。"
}
labels["values-fa"] = {
    "obhodus_on":"بدون سانسور","obhodus_off":"سانسور فعال است",
    "obhodus_starting":"در حال رفع سانسور…","obhodus_stopping":"در حال قطع اتصال…",
    "obhodus_failed":"اتصال برقرار نشد","obhodus_reconnecting":"در حال بازیابی اتصال…",
    "obhodus_technical_stopping":"در حال قطع اتصال","obhodus_technical_reconnecting":"در حال اتصال مجدد",
    "obhodus_routes_summary":"مسیرهای ترافیک را مدیریت کنید.","obhodus_apps_summary":"برنامه‌هایی را که از Обходус استفاده می‌کنند انتخاب کنید."
}
for locale,title in {"values":"One step to freedom","values-ru":"Свобода в одном шаге","values-zh":"自由仅一步之遥","values-fa":"یک قدم تا آزادی"}.items():
    labels[locale]["obhodus_setup"]=title
for locale,(title,keep) in {"values":("Remove server?","Keep"),"values-ru":("Удалить сервер?","Оставить"),"values-zh":("删除服务器？","保留"),"values-fa":("سرور حذف شود؟","نگه داشتن")}.items():
    labels[locale].update(obhodus_remove_server=title,obhodus_keep_server=keep)
# Notification copy only: the existing localization map and service states
# stay intact. Proxy mode and error/waiting warnings remain explicit.
for locale in labels:
    words=labels[locale]
    words.update(notification_vpn_connected=words["obhodus_on"],
                 notification_connecting=words["obhodus_starting"],
                 notification_reconnecting=words["obhodus_reconnecting"],
                 notification_stop={"values":"Disconnect","values-ru":"Отключить","values-zh":"断开连接","values-fa":"قطع اتصال"}[locale])
for f in sorted((root/resources).glob("values*/strings.xml")):
    p=f.relative_to(root).as_posix()
    s=read(p).replace("VPN Flow","Обходус")
    for key,value in labels.get(f.parent.name,{}).items():
        pattern=r'(<string name="'+re.escape(key)+r'">)[^<]*(</string>)'
        if re.search(pattern,s):
            s=re.sub(pattern,lambda m:m[1]+value+m[2],s,count=1)
        elif key.startswith("obhodus_"):
            s=one(s,"</resources>",'    <string name="'+key+'">'+value+'</string>\n</resources>')
    ET.fromstring(s)
    write(p,s)

# Synchronize the canonical English disclosure and transport help with the
# already rebranded resource strings. Only the displayed brand changes.
# Update exact expected display text in existing regression tests; never
# weaken their assertions or change import parsing/validation.
brand_only = {
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt": [
        ('.setContentTitle("VPN Flow")', '.setContentTitle("Обходус")')
    ],
    ui+"components/VpnDisclosureScreen.kt": [
        ("VPN Flow connects using", "Обходус connects using"),
        ("VPN Flow does not run it", "Обходус does not run it")
    ],
    ui+"features/home/TransportMismatch.kt": [
        ("VPN Flow runs", "Обходус runs")
    ],
    "sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/components/DisclosureBlocksTest.kt": [
        ("VPN Flow connects using", "Обходус connects using")
    ],
    "sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/features/home/TransportMismatchTest.kt": [
        ("VPN Flow runs", "Обходус runs")
    ],
    "sharedUI/src/commonTest/kotlin/org/olcbox/app/ui/features/home/HomeScreenModelImportLinkTest.kt": [
        ("error: Not a VPN Flow import link", "error: Not a Обходус import link")
    ],
}
for p, pairs in brand_only.items():
    s=read(p)
    for old,new in pairs:
        s=one(s,old,new)
    write(p,s)

# Give the compact settings hub full-area downward dismiss priority.
# Nested long lists keep scroll priority; horizontal gestures/taps keep their slop checks.
from settings_host import patch_settings_host
p=android+"activities/AndroidMainScreen.kt"
write(p,patch_settings_host(read(p)))

p=android+"activities/AndroidAppSettingsSheets.kt"
s=read(p).replace("VPN Flow","Обходус")
s=one(s,"    onDismiss: () -> Unit,",
    "    onDismiss: () -> Unit,\n    onDismissGesturePriorityChanged: (Boolean) -> Unit = {},")
s=one(s,"    var autoBypassPackages by remember { mutableStateOf<Set<String>>(emptySet()) }",
    """    LaunchedEffect(route) {
        onDismissGesturePriorityChanged(
            route == AppSettingsRoute.Hub || route == AppSettingsRoute.ConnectionSettings
        )
    }
    var autoBypassPackages by remember { mutableStateOf<Set<String>>(emptySet()) }""")
s=imports(s,["androidx.compose.ui.draw.rotate","androidx.compose.foundation.border","org.olcbox.app.ui.theme.ObhodusLime","org.olcbox.app.ui.theme.ObhodusInk"])
# The settings Surface is a translucent tint over the retained, blurred Home.
# Unsupported Android versions / other entry points stay opaque.
s=one(s,"    onDismissGesturePriorityChanged: (Boolean) -> Unit = {},",
    "    onDismissGesturePriorityChanged: (Boolean) -> Unit = {},\n    glassBackdrop: Boolean = false,")
s=one(s,"modifier = Modifier.fillMaxSize(),\n        color = MaterialTheme.colorScheme.background",
    "modifier = Modifier.fillMaxSize(),\n        color = MaterialTheme.colorScheme.background.copy(alpha = if (glassBackdrop) 0.78f else 1f)")
row_start=s.index("private fun SettingsNavigationRow(")
row_end=s.index("\n@Composable",row_start)
row=s[row_start:row_end]
row=one(row,"containerColor = scheme.surfaceContainerLow",
    "containerColor = scheme.surfaceContainerLow.copy(alpha = 0.90f)")
s=s[:row_start]+row+s[row_end:]
# Shared title is rendered once by AndroidMainScreen, not by either settings root.
s=one(s,"    onDismissGesturePriorityChanged: (Boolean) -> Unit = {},",
    "    onDismissGesturePriorityChanged: (Boolean) -> Unit = {},\n    onSharedTitleVisibilityChanged: (Boolean) -> Unit = {},")
s=one(s,"    LaunchedEffect(route) {\n        onDismissGesturePriorityChanged(",
    """    LaunchedEffect(route) {
        onSharedTitleVisibilityChanged(route == AppSettingsRoute.Hub ||
            (directSettings && route == AppSettingsRoute.ConnectionSettings))
        onDismissGesturePriorityChanged(""")
# Hub and direct settings use the same height as the previous direct title box.
s=one(s,"                PkScreenHeader(title = stringResource(Res.string.settings_title), onBack = { closeSheet() })",
    "                Spacer(Modifier.fillMaxWidth().height(48.dp))")
header=r'(?s)            Box\(Modifier\.fillMaxWidth\(\)\.padding\(horizontal = 16\.dp, vertical = 10\.dp\)\.height\(44\.dp\),.*?text = stringResource\(Res\.string\.settings_title\),.*?\n            }'
s,count=re.subn(header,"            Spacer(Modifier.fillMaxWidth().height(48.dp))",s,count=1)
assert count == 1, "Direct settings header anchor"
# Server slot lives at the top of either actual settings root, never both.
s=one(s,"    onDismissGesturePriorityChanged: (Boolean) -> Unit = {},",
    "    onDismissGesturePriorityChanged: (Boolean) -> Unit = {},\n    serverContent: @Composable () -> Unit = {},")
s=one(s,"                    AppSettingsRoute.Hub -> AppSettingsHubContent(\n",
    "                    AppSettingsRoute.Hub -> AppSettingsHubContent(\n                        serverContent = serverContent,\n")
s=one(s,"                    AppSettingsRoute.ConnectionSettings -> ConnectionSettingsContent(\n",
    "                    AppSettingsRoute.ConnectionSettings -> ConnectionSettingsContent(\n                        serverContent = { if (directSettings) serverContent() },\n")
s=one(s,"private fun AppSettingsHubContent(\n","private fun AppSettingsHubContent(\n    serverContent: @Composable () -> Unit,\n")
s=one(s,"private fun ConnectionSettingsContent(\n","private fun ConnectionSettingsContent(\n    serverContent: @Composable () -> Unit,\n")
hub_start=s.index("private fun AppSettingsHubContent(")
hub_end=s.index("\n@Composable",hub_start)
hub=s[hub_start:hub_end]
hub=one(hub,"        SettingsNavigationRow(","        serverContent()\n        SettingsNavigationRow(") if hub.count("        SettingsNavigationRow(")==1 else hub.replace("        SettingsNavigationRow(","        serverContent()\n        SettingsNavigationRow(",1)
s=s[:hub_start]+hub+s[hub_end:]
conn_start=s.index("private fun ConnectionSettingsContent(")
conn_end=s.index("\n@Composable",conn_start)
conn=s[conn_start:conn_end]
conn=one(conn,"        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {",
    "        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {\n            serverContent()")
s=s[:conn_start]+conn+s[conn_end:]
# Stamp after existing true version footer, not a clickable or official badge.
pat=r'(Text\(\s*text = "Обходус · v" \+ CurrentAppInfo\.value\.version\.removePrefix\("v"\),.*?\n\s*\))'
matches=list(re.finditer(pat,s,re.S))
if len(matches) != 2 and len(matches) != 1:
    raise SystemExit("Unexpected version footer count: "+str(len(matches)))
for m in reversed(matches):
    s=s[:m.end()]+"\n                ObhodusStamp()"+s[m.end():]
s+='''
@Composable
private fun ObhodusStamp() {
    Box(Modifier.fillMaxWidth().padding(top = 6.dp, bottom = 8.dp), contentAlignment = Alignment.Center) {
        Text(
            text = "ОДОБРЕНО РОСКОМОБХОДОМ",
            modifier = Modifier.rotate(-3f)
                .clip(RoundedCornerShape(8.dp))
                .background(ObhodusLime)
                .border(1.5.dp, ObhodusInk, RoundedCornerShape(8.dp))
                .padding(horizontal = 12.dp, vertical = 8.dp),
            color = ObhodusInk, textAlign = androidx.compose.ui.text.style.TextAlign.Center,
            style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Bold)
        )
    }
}
'''
# Add concise descriptions in place of formerly blank row values.
for key, value in [("settings_routing","obhodus_routes_summary"),("split_tunneling_title","obhodus_apps_summary"),("flow_notifications_title","flow_notifications_summary")]:
    s=s.replace('title = stringResource(Res.string.'+key+'),\n                value = "",',
                'title = stringResource(Res.string.'+key+'),\n                value = stringResource(Res.string.'+value+'),')
s=imports(s,["multiplatform_app.sharedui.generated.resources.obhodus_routes_summary","multiplatform_app.sharedui.generated.resources.obhodus_apps_summary"])
# The previous layered settings overlay can emit repeated imports.
seen_imports=set()
def distinct_import(m):
    name=m.group(0)
    if name in seen_imports:
        return ""
    seen_imports.add(name)
    return name
s=re.sub(r"(?m)^import [^\n]+\n",distinct_import,s)
write(p,s)

# Only visible literal names in the manifest and resources, not internal identifiers.
p="androidApp/src/main/AndroidManifest.xml"
s=read(p)
s=one(s,'android:label="VPN Flow"','android:label="Обходус"')
write(p,s)
p=res+"values/strings.xml"
s=read(p).replace("VPN Flow","Обходус")
write(p,s)

# Fixed platform window/splash colors in all four existing qualifiers.
for qualifier,dark,modern in [("values",False,False),("values-v31",False,True),("values-night",True,False),("values-night-v31",True,True)]:
    bg="#111318" if dark else "#F5F5F4"
    fg="false" if dark else "true"
    accent="#C6FF4D" if dark else "#405800"
    parent="@android:style/Theme.Material.NoActionBar" if dark else "@android:style/Theme.Material.Light.NoActionBar"
    splash='        <item name="android:windowSplashScreenBackground">'+bg+'</item>\n' if modern else ""
    write(res+qualifier+"/vpnflow_theme.xml",f'''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="VpnFlowTheme" parent="{parent}">
        <item name="android:windowBackground">{bg}</item>
{splash}        <item name="android:colorAccent">{accent}</item>
        <item name="android:windowLightStatusBar">{fg}</item>
        <item name="android:windowLightNavigationBar">{fg}</item>
    </style>
</resources>
''')

# All vector contours originate in the three approved images. Use flat brand
# backgrounds, preserving contour geometry. Adaptive foreground fits the
# central 66dp safe zone, including the three rays.
art=json.loads((Path(__file__).parent/"approved_contours.json").read_text())
def path(fill,d):
    return f'    <path android:fillColor="{fill}" android:fillType="evenOdd" android:pathData="{d}"/>\n'
def vector(body,viewport=320,dp=160):
    return f'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="{dp}dp" android:height="{dp}dp" android:viewportWidth="{viewport}" android:viewportHeight="{viewport}">
{body}</vector>
'''
rounded="M76,8 H244 Q312,8 312,76 V244 Q312,312 244,312 H76 Q8,312 8,244 V76 Q8,8 76,8 Z"
def drawing(key, background=None):
    a=art[key]
    return (path(background,rounded) if background else "")+path("#FFFFFF",a["white"])+path("#111318",a["dark"])
for key,bg in [("connected","#C6FF4D"),("disconnected","#E8E6FF")]:
    write(resources+"drawable/obhodus_"+key+".xml",vector(drawing(key,bg)))
# The launcher uses the same smooth silhouette as the animated mascot.
# The continuous white fill plus a centered black stroke cannot separate.
motion_source=(Path(__file__).parent/"motion/ObhodusArtwork.kt").read_text()
head_match=re.search(r'private val head = path\("([^"]+)"\)',motion_source)
assert head_match, "Canonical mascot head missing"
head_d=head_match.group(1)
portal_d="M42 228 C42 208 97 195 164 195 C231 195 286 208 286 228 C286 248 231 261 164 261 C97 261 42 248 42 228 Z"
lip_d="M0 0 H320 V217 C267 237 217 245 164 245 C111 245 61 237 0 217 Z"
# Three round rays follow a compact 22-degree fan and sit closer to the raised head.
rays_d="M205 94 L216 67 M229 111 L249 90 M246 136 L272 123"
def stroked(d,fill,stroke,width):
    return f'    <path android:pathData="{d}" android:fillColor="{fill}" android:strokeColor="{stroke}" android:strokeWidth="{width}" android:strokeLineCap="round" android:strokeLineJoin="round"/>\n'
def smooth_icon():
    return ('    <group android:translateX="-5" android:translateY="-19">\n'
        +path("#111318",portal_d)
        +'    <group>\n'
        +f'    <clip-path android:pathData="{lip_d}"/>\n'
        +'    <group android:pivotX="143" android:pivotY="110" android:scaleX="0.88" android:scaleY="0.88" android:translateX="21" android:translateY="25">\n'
        +stroked(head_d,"#FFFFFF","#111318",11)
        +path("#111318","M117 176.5 A7.5 7.5 0 1 1 117 191.5 A7.5 7.5 0 1 1 117 176.5 Z M174 176.5 A7.5 7.5 0 1 1 174 191.5 A7.5 7.5 0 1 1 174 176.5 Z")
        +stroked("M137 197.5 H153","#00000000","#111318",7)
        +'    </group>\n    </group>\n'
        +"    </group>\n"
        +stroked(rays_d,"#00000000","#111318",13))
write(resources+"drawable/obhodus_setup_art.xml",vector(path("#E8E6FF",rounded)+smooth_icon()))
write(res+"drawable/vpnflow_launcher.xml",vector(path("#C6FF4D",rounded)+smooth_icon(),320,108))
write(res+"drawable/vpnflow_launcher_bg.xml",vector(path("#C6FF4D","M0,0 H108 V108 H0 Z"),108,108))
def safe(body):
    return '    <group android:scaleX="0.25" android:scaleY="0.25" android:translateX="14" android:translateY="14">\n'+body+"    </group>\n"
write(res+"drawable/vpnflow_launcher_fg.xml",vector(safe(smooth_icon()),108,108))
# Keep the already-tested themed icon and tile masks separate for now.
write(res+"drawable/obhodus_monochrome.xml",vector(safe(path("#FFFFFFFF",art["icon"]["dark"])),108,108))
adaptive='''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/vpnflow_launcher_bg"/>
    <foreground android:drawable="@drawable/vpnflow_launcher_fg"/>
</adaptive-icon>
'''
write(res+"drawable-v26/vpnflow_launcher.xml",adaptive)
write(res+"drawable-v33/vpnflow_launcher.xml",adaptive.replace("</adaptive-icon>",'    <monochrome android:drawable="@drawable/obhodus_monochrome"/>\n</adaptive-icon>'))
# Preserve the exact approved QS contour, enlarge and center only.
from qs_tile import vector as qs_vector
write(res+"drawable/vpnflow_qs_tile.xml",qs_vector(art["icon"]["dark"]))
for p in changed:
    if p.endswith(".xml"): ET.fromstring(read(p))
print("OBHODUS_UI_ONLY",len(changed))
for p in sorted(changed):
    print(p,hashlib.sha256((root/p).read_bytes()).hexdigest())
