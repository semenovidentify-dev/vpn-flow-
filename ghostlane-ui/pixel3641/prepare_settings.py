#!/usr/bin/env python3
"""341: preserve 340 service/core, improve settings layout and reserve key import."""
from pathlib import Path
import re, sys
root = Path(sys.argv[1]).resolve()
base = root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities"
def one(s,a,b):
    assert s.count(a) == 1, (a[:180], s.count(a))
    return s.replace(a,b,1)

main = base / "AndroidMainScreen.kt"
s = main.read_text()
if "import androidx.compose.foundation.layout.width\n" not in s and "import androidx.compose.foundation.layout.*\n" not in s:
    s = s.replace("package org.olcbox.app.ui.activities\n", "package org.olcbox.app.ui.activities\nimport androidx.compose.foundation.layout.width\n", 1)
s = one(s, "    val settingsHapticView = LocalView.current",
    "    val settingsHapticView = LocalView.current\n    var reserveOpen341 by remember { mutableStateOf(false) }")
s = one(s, """            serverContent = {
                ObhodusSettingsServers(viewModel, locationViewModel,
                    enabled = !homeState.isVpnLoading,
                    onImported = { reloadLocationsAfterImport() })
            },""", """            serverContent = {
                ObhodusSettingsServers(viewModel, locationViewModel,
                    enabled = !homeState.isVpnLoading,
                    onImported = { reloadLocationsAfterImport() },
                    onReserveClick = { reserveOpen341 = true })
            },
            reserveContent = {
                val locations341 = locationViewModel.locations.toList()
                val primary341 = (locations341.firstOrNull { it.storageId == locationViewModel.selectedLocationId }
                    ?: locations341.firstOrNull())?.config
                primary341?.let {
                    org.olcbox.app.vpn.ReserveCard338(it, !homeState.isVpnLoading,
                        reserveOpen341, { reserveOpen341 = true }, { reserveOpen341 = false })
                }
            },""")
s = one(s, "    onImported: () -> Unit\n) {", "    onImported: () -> Unit,\n    onReserveClick: () -> Unit\n) {")
s = one(s, """    selected?.config?.let { primary ->
        org.olcbox.app.vpn.ReserveCard338(primary, enabled && !importing)
    }
""", "")
# Preserve exactly the existing replace handler; align both actions on one right rail.
start = s.index("private fun ObhodusSettingsServers(")
end = s.index("\n}",start)+2
part = s[start:end]
a = part.index("            androidx.compose.material3.TextButton(")
b = part.index("obhodus_pdf_replace_server), fontWeight = FontWeight.Bold) }",a) + len("obhodus_pdf_replace_server), fontWeight = FontWeight.Bold) }")
button = part[a:b]
assert "expectedId = selected.storageId" in button
button = one(button,"modifier = Modifier.heightIn(min = 48.dp)","modifier = Modifier.width(116.dp).heightIn(min = 48.dp)")
button = one(button,"containerColor = androidx.compose.ui.graphics.Color.Transparent,","containerColor = scheme.surfaceContainerHighest,")
button = one(button,"contentColor = org.olcbox.app.ui.theme.obhodusActionGreen(),","contentColor = scheme.onSurface,")
button = one(button,"disabledContainerColor = androidx.compose.ui.graphics.Color.Transparent,","disabledContainerColor = scheme.surfaceContainerHighest,")
# A second matched neutral action for eligible MTS profiles. Do not expose it for unrelated servers.
part = part[:a] + """            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
""" + "\n".join("    "+line for line in button.splitlines()) + """
                if (selected.config?.normalized()?.let(org.olcbox.app.vpn.ReservePlan338::eligible) == true) {
                    androidx.compose.material3.TextButton(
                        onClick = onReserveClick, enabled = enabled && !importing,
                        modifier = Modifier.width(116.dp).heightIn(min = 48.dp),
                        shape = androidx.compose.foundation.shape.CircleShape,
                        colors = androidx.compose.material3.ButtonDefaults.textButtonColors(
                            containerColor = scheme.surfaceContainerHighest,
                            contentColor = scheme.onSurface,
                            disabledContainerColor = scheme.surfaceContainerHighest,
                            disabledContentColor = scheme.onSurfaceVariant.copy(alpha = .38f)
                        )
                    ) { Text("Настроить", fontWeight = FontWeight.Bold) }
                }
            }""" + part[b:]
# Prevent a double rounded background inside the shared parent card.
# Existing row padding and its server avatar stay intact.
part, n = re.subn(r"(?s)Row\(Modifier\.fillMaxWidth\(\)\.clip\(RoundedCornerShape\(20\.dp\)\)\s*\.background\(scheme\.surfaceContainerLow\)(?:\.border\([^\n]*?\))?\s*\.padding", "Row(Modifier.fillMaxWidth().padding", part, count=1)
assert n == 1
s = s[:start]+part+s[end:]
main.write_text(s)

sheet = base / "AndroidAppSettingsSheets.kt"
s = sheet.read_text()
if "import androidx.compose.material3.HorizontalDivider\n" not in s and "import androidx.compose.material3.*\n" not in s:
    s = s.replace("package org.olcbox.app.ui.activities\n", "package org.olcbox.app.ui.activities\nimport androidx.compose.material3.HorizontalDivider\n", 1)
s = one(s, "    serverContent: @Composable () -> Unit = {},",
    "    serverContent: @Composable () -> Unit = {},\n    reserveContent: @Composable () -> Unit = {},")
s = one(s, "                        serverContent = { if (directSettings) serverContent() },",
    "                        serverContent = { if (directSettings) serverContent() },\n                        reserveContent = reserveContent,")
a = s.index("private fun ConnectionSettingsContent(")
b = s.index("\n) {", a)
part = one(s[a:b], "    serverContent: @Composable () -> Unit,", "    serverContent: @Composable () -> Unit,\n    reserveContent: @Composable () -> Unit,")
s = s[:a] + part + s[b:]
s = one(s, """            Text(stringResource(Res.string.obhodus_pdf_connection), color = scheme.onSurfaceVariant,
                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(bottom = 8.dp))
""", "")
s = one(s, """            serverContent()
            Spacer(Modifier.height(12.dp))
            Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
                .background(scheme.surfaceContainerLow)) {
                SmartConnectionSettingsRow334()
            }""", """            Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
                .background(scheme.surfaceContainerLow)) {
                serverContent()
                Spacer(Modifier.height(8.dp))
                SmartConnectionSettingsRow334()
            }""")
s = one(s, "                PdfSettingsRow(stringResource(Res.string.settings_routing), routingMode.localizedTitle(), ObhodusPdfIcons.Route, enabled, onRoutingClick)",
    "                reserveContent()\n                HorizontalDivider(color = scheme.outlineVariant)\n                PdfSettingsRow(stringResource(Res.string.settings_routing), routingMode.localizedTitle(), ObhodusPdfIcons.Route, enabled, onRoutingClick)")
sheet.write_text(s)
print("OBHODUS_341_LAYOUT_SOURCE PASS")
