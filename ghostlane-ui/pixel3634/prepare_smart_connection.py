#!/usr/bin/env python3
"""Stage 334 Android controller integration after verified 333 app overlays."""
from pathlib import Path
import sys
import re
HERE = Path(__file__).resolve().parent
COMMON = "sharedUI/src/commonMain/kotlin/org/olcbox/app/"
TEST = "sharedUI/src/commonTest/kotlin/org/olcbox/app/"
ANDROID = "sharedUI/src/androidMain/kotlin/org/olcbox/app/"

def one(s, old, new):
    assert s.count(old) == 1, (old[:120], s.count(old))
    return s.replace(old, new, 1)

def imp(s, name):
    line = "import " + name + "\n"
    if line in s: return s
    at = s.index("\n", s.index("package ")) + 1
    return s[:at] + line + s[at:]

def apply(root):
    root = Path(root).resolve()
    pending = {}
    for rel, src in (
        (COMMON + "vpn/SmartConnection334.kt", "SmartConnection334.kt"),
        (TEST + "vpn/SmartConnection334Test.kt", "SmartConnection334Test.kt"),
        (ANDROID + "vpn/SmartNetworkObserver334.kt", "SmartNetworkObserver334.kt"),
        (ANDROID + "vpn/SmartConnectionService334.kt", "SmartConnectionService334.kt"),
    ):
        p = root / rel
        assert not p.exists(), p
        pending[p] = (HERE / src).read_text()
    p = root / "androidApp/src/main/AndroidManifest.xml"
    s = p.read_text()
    assert "android.permission.FOREGROUND_SERVICE_SPECIAL_USE" in s
    anchor = '        <service\n            android:name="org.olcbox.app.vpn.service.OlcboxVpnService"'
    s = one(s, anchor, '''        <service
            android:name="org.olcbox.app.vpn.SmartConnectionService334"
            android:exported="false"
            android:foregroundServiceType="specialUse">
            <property
                android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"
                android:value="User enabled VPN automation on physical cellular network" />
        </service>

''' + anchor)
    pending[p] = s

    p = root / (ANDROID + "vpn/service/OlcboxVpnService.kt")
    s = p.read_text()
    s = imp(s, "org.olcbox.app.vpn.SmartConnectionControl334")
    anchor = "            OlcboxVpnActions.ACTION_STOP_VPN -> {\n"
    s = one(s, anchor, '''            SmartConnectionControl334.ACTION_PARK -> {
                // Check real system ownership here, not a stale UI snapshot.
                val managed = startedBySystem || (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q &&
                    runCatching { isAlwaysOn || isLockdownEnabled }.getOrDefault(true))
                if (managed || !SmartConnectionControl334.enabled.value) {
                    SmartConnectionControl334.parkFinished()
                    if (managed) SmartConnectionControl334.disarm(this)
                    return START_NOT_STICKY
                }
                addLog("Smart connection: parking on Wi-Fi")
                cleanup()
                return START_NOT_STICKY
            }
''' + anchor + "                SmartConnectionControl334.disarm(this)\n")
    s = one(s, "    override fun onRevoke() {\n", "    override fun onRevoke() {\n        SmartConnectionControl334.disarm(this)\n")
    s = one(s, "        cleanup(stopService = false)\n    }\n\n    override fun onRevoke()", "        cleanup(stopService = false)\n        SmartConnectionControl334.parkFinished()\n    }\n\n    override fun onRevoke()")
    pending[p] = s

    p = root / (ANDROID + "ui/activities/AndroidAppSettingsSheets.kt")
    s = p.read_text()
    for name in (
        "androidx.compose.foundation.selection.toggleable",
        "androidx.compose.runtime.collectAsState",
        "androidx.compose.foundation.background",
        "androidx.compose.foundation.border",
        "androidx.compose.foundation.shape.CircleShape",
        "androidx.compose.ui.draw.clip",
        "org.olcbox.app.ui.theme.ObhodusLime",
        "org.olcbox.app.vpn.SmartConnectionControl334",
    ): s = imp(s, name)
    # Reuse 333's actual root card and its established 8/40/12/16 grid.
    anchor = "                PdfSettingsRow(stringResource(Res.string.split_tunneling_title), splitTunnelSettings.mode.title(), ObhodusPdfIcons.Apps, enabled, onSplitTunnelingClick)"
    s = one(s, anchor, anchor + "\n                SmartConnectionSettingsRow334()")
    s += '''
@Composable
private fun SmartConnectionSettingsRow334() {
    val context = LocalContext.current
    val scheme = MaterialTheme.colorScheme
    val checked by SmartConnectionControl334.enabled.collectAsState()
    Row(Modifier.fillMaxWidth()
        .toggleable(value = checked, role = androidx.compose.ui.semantics.Role.Switch,
            onValueChange = { on ->
                if (!on) SmartConnectionControl334.disarm(context)
                else if (!SmartConnectionControl334.arm(context))
                    android.widget.Toast.makeText(context,
                        "Сначала разрешите VPN и подключитесь вручную", android.widget.Toast.LENGTH_LONG).show()
            })
        .padding(start = 8.dp, end = 16.dp, top = 12.dp, bottom = 12.dp)
        .heightIn(min = 40.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(40.dp), contentAlignment = Alignment.Center) {
            Icon(ObhodusPdfIcons.Globe, null, tint = obhodusSettingsIconColor(),
                modifier = Modifier.size(30.dp))
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text("Только мобильная сеть",
                style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                color = scheme.onSurface)
            Text("VPN автоматически на LTE / 5G",
                style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant)
        }
        Spacer(Modifier.width(8.dp))
        SmartConnectionSwitch334(checked)
    }
}

/** Same 44 x 26dp footprint; the settings row owns the toggle semantics. */
@Composable
private fun SmartConnectionSwitch334(checked: Boolean) {
    val scheme = MaterialTheme.colorScheme
    val track = if (checked) ObhodusLime else scheme.surfaceContainerHighest
    val white = androidx.compose.ui.graphics.Color.White
    val rim = androidx.compose.ui.graphics.Color(0x1A637229)
    Box(
        Modifier.size(width = 44.dp, height = 26.dp)
            .clip(CircleShape)
            .background(track)
            .padding(3.dp),
        contentAlignment = if (checked) Alignment.CenterEnd else Alignment.CenterStart
    ) {
        Box(Modifier.size(20.dp)
            .clip(CircleShape)
            .background(white)
            .border(0.5.dp, rim, CircleShape))
    }
}
'''
    pending[p] = s
    for p,s in pending.items():
        imports = re.findall(r"(?m)^import (.*)$", s)
        assert len(imports) == len(set(imports)), p
    for p,s in pending.items():
        p.write_text(s)
        print("OBHODUS_334_SCOPE", p.relative_to(root))
    print("OBHODUS_334_SOURCE PASS")

if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("use <verified 333 effective app tree>, assertions enabled")
    apply(Path(sys.argv[1]))
