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
for name in ("androidx.compose.foundation.rememberScrollState", "androidx.compose.foundation.verticalScroll"):
    if "import " + name + "\n" not in s:
        s = s.replace("package org.olcbox.app.ui.activities\n", "package org.olcbox.app.ui.activities\nimport " + name + "\n", 1)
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
# 342: one neutral text-only account action; existing replace transaction
# is moved intact into an account detail page, not duplicated.
start = s.index("private fun ObhodusSettingsServers(")
end = s.index("\n}",start)+2
part = s[start:end]
part = one(part,
    "    val selected = locations.firstOrNull { it.storageId == selectedId } ?: locations.firstOrNull()",
    "    val selected = locations.firstOrNull { it.storageId == selectedId } ?: locations.firstOrNull()\n    var accountOpen342 by remember(selected?.storageId) { mutableStateOf(false) }")
a = part.index("            androidx.compose.material3.TextButton(")
b = part.index("obhodus_pdf_replace_server), fontWeight = FontWeight.Bold) }",a) + len("obhodus_pdf_replace_server), fontWeight = FontWeight.Bold) }")
button = part[a:b]
assert "expectedId = selected.storageId" in button
assert "onComplete = {" in button and "onError = {" in button and "onImported()" in button
button = one(button,"contentColor = org.olcbox.app.ui.theme.obhodusActionGreen(),","contentColor = scheme.onSurfaceVariant,")
button = one(button,"Text(stringResource(Res.string.obhodus_pdf_replace_server), fontWeight = FontWeight.Bold)","Text(\"Заменить ключ\", fontWeight = FontWeight.Medium)")
button = one(button,"onComplete = {\n                            importing = false","onComplete = {\n                            importing = false\n                            accountOpen342 = false")
part = part[:a] + """            androidx.compose.material3.TextButton(
                onClick = { accountOpen342 = true }, enabled = enabled && !importing,
                modifier = Modifier.heightIn(min = 48.dp),
                colors = androidx.compose.material3.ButtonDefaults.textButtonColors(
                    containerColor = androidx.compose.ui.graphics.Color.Transparent,
                    contentColor = scheme.onSurfaceVariant,
                    disabledContainerColor = androidx.compose.ui.graphics.Color.Transparent,
                    disabledContentColor = scheme.onSurfaceVariant.copy(alpha = .38f)
                )
            ) { Text("Настроить", fontWeight = FontWeight.Medium) }""" + part[b:]
anchor = "    if (locations.isEmpty()) Column("
detail = """    if (selected != null && accountOpen342) {
        androidx.compose.ui.window.Dialog(
            onDismissRequest = { if (!importing) accountOpen342 = false },
            properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = true)
        ) {
            androidx.compose.material3.Surface(modifier = Modifier.fillMaxSize(), color = scheme.background) {
                Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)) {
                    Row(Modifier.fillMaxWidth().heightIn(min = 56.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text("Подключение", modifier = Modifier.weight(1f),
                            style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Bold), color = scheme.onSurface)
                        IconButton(onClick = { accountOpen342 = false }, enabled = !importing, modifier = Modifier.size(48.dp)) {
                            Icon(org.olcbox.app.ui.icons.ObhodusPdfIcons.Close, "Закрыть подключение",
                                tint = scheme.onSurface, modifier = Modifier.size(24.dp))
                        }
                    }
                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(scheme.surfaceContainerLow).padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            androidx.compose.foundation.Image(painterResource(Res.drawable.obhodus_pdf_cat_avatar),
                                contentDescription = null, modifier = Modifier.size(40.dp))
                            Spacer(Modifier.size(12.dp))
                            Text(locationDisplayParts(selected).second.ifBlank { selected.fullName },
                                modifier = Modifier.weight(1f), style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                                color = scheme.onSurface)
                        }
                        Text("Скопируйте новый ключ, чтобы заменить текущее подключение.",
                            style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant)
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
""" + "\n".join("                "+line for line in button.splitlines()) + """
                        }
                    }
                    if (selected.config?.normalized()?.let(org.olcbox.app.vpn.ReservePlan338::eligible) == true) {
                        androidx.compose.material3.TextButton(
                            onClick = { accountOpen342 = false; onReserveClick() }, enabled = enabled && !importing,
                            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                            colors = androidx.compose.material3.ButtonDefaults.textButtonColors(
                                contentColor = scheme.onSurfaceVariant,
                                containerColor = androidx.compose.ui.graphics.Color.Transparent
                            )
                        ) { Text("Способ подключения", fontWeight = FontWeight.Medium) }
                    }
                }
            }
        }
    }
"""
part = one(part, anchor, detail + anchor)
assert part.count("onReplaceActiveFromClipboard(") == 1
assert part.count('Text("Настроить",') == 1
assert part.count('Text("Заменить ключ",') == 1
# Prevent a double rounded background inside the shared parent card.
# Existing row padding and its server avatar stay intact.
part, n = re.subn(r"(?s)Row\(Modifier\.fillMaxWidth\(\)\.clip\(RoundedCornerShape\(20\.dp\)\)\s*\.background\(scheme\.surfaceContainerLow\)(?:\.border\([^\n]*?\))?\s*\.padding", "Row(Modifier.fillMaxWidth().padding", part, count=1)
assert n == 1
s = s[:start]+part+s[end:]
main.write_text(s)

sheet = base / "AndroidAppSettingsSheets.kt"
s = sheet.read_text()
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
    "                reserveContent()\n                PdfSettingsRow(stringResource(Res.string.settings_routing), routingMode.localizedTitle(), ObhodusPdfIcons.Route, enabled, onRoutingClick)")
sheet.write_text(s)
print("OBHODUS_342_ACCOUNT_LAYOUT_SOURCE PASS")
