#!/usr/bin/env python3
"""Source-only settings polish after the complete 332 overlays and 333 release polish."""
from pathlib import Path
import re
import sys

UI = "sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/"
ANDROID = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/"

def one(s, old, new):
    assert s.count(old) == 1, (old[:120], s.count(old))
    return s.replace(old, new, 1)

def span(s, name):
    hits = list(re.finditer(r"(?m)^(?:(?:private|internal|public) )?fun " + re.escape(name) + r"\(", s))
    assert len(hits) == 1, (name, len(hits))
    start = hits[0].start()
    end = s.index("\n}", start) + 2
    return start, end

def edit(s, name, f):
    start, end = span(s, name)
    return s[:start] + f(s[start:end]) + s[end:]

def add_import(s, name):
    line = "import " + name + "\n"
    if line in s:
        return s
    at = s.index("\n", s.index("package ")) + 1
    return s[:at] + line + s[at:]

def drop_import(s, name):
    return s.replace("import " + name + "\n", "")

def apply(root):
    root = Path(root).resolve()
    pending = {}
    # Use the same grid on all three screens: card inset 8, icon slot 40,
    # label gap 12 => x60; card outer inset remains 20.
    p = root / (ANDROID + "AndroidAppSettingsSheets.kt")
    s = p.read_text()
    old = s
    s = one(s, 'Text(stringResource(Res.string.obhodus_pdf_connection), color = scheme.onSurfaceVariant,\n                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 12.dp, bottom = 8.dp))',
            'Text(stringResource(Res.string.obhodus_pdf_connection), color = scheme.onSurfaceVariant,\n                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 8.dp, bottom = 8.dp))')
    for fn in ("PdfSettingsRow", "SplitTunnelRoutingOption"):
        a, b = span(s, fn)
        part = s[a:b]
        assert "padding(start = 8.dp, end = 16.dp, top = 12.dp, bottom = 12.dp)" in part
        assert "Modifier.size(40.dp)" in part and "Spacer(Modifier.width(12.dp))" in part
    assert s.count("onClick = ") == old.count("onClick = ")
    pending[p] = s

    p = root / (ANDROID + "AndroidMainScreen.kt")
    s = p.read_text()
    def server(part):
        part = one(part, "contentDescription = null, modifier = Modifier.size(40.dp))\n            Spacer(Modifier.size(8.dp))",
                    "contentDescription = null, modifier = Modifier.size(40.dp))\n            Spacer(Modifier.size(12.dp))")
        part = one(part, "androidx.compose.material3.OutlinedButton(\n                onClick = {",
                    "androidx.compose.material3.TextButton(\n                onClick = {")
        part = one(part, "                border = androidx.compose.foundation.BorderStroke(2.dp, scheme.onSurface.copy(alpha = if (enabled) 1f else .38f)),\n", "")
        part = one(part, "colors = androidx.compose.material3.ButtonDefaults.outlinedButtonColors(contentColor = scheme.onSurface)",
                    "colors = androidx.compose.material3.ButtonDefaults.textButtonColors(\n                    contentColor = org.olcbox.app.ui.theme.obhodusActionGreen(),\n                    disabledContentColor = scheme.onSurfaceVariant.copy(alpha = .38f))")
        assert "modifier = Modifier.heightIn(min = 48.dp)" in part
        assert "expectedId = selected.storageId" in part and "enabled = enabled && !importing" in part
        return part
    s = edit(s, "ObhodusSettingsServers", server)
    pending[p] = s

    p = root / (UI + "theme/ObhodusColors.kt")
    s = p.read_text()
    assert "internal val ObhodusLime = Color(0xFFD7FF3E)" in s
    # Brand lime is retained on dark surfaces. A darker green is necessary
    # for a readable small text action against the white settings card.
    s = add_import(s, "androidx.compose.ui.graphics.luminance")
    assert "fun obhodusActionGreen(" not in s
    s = s.rstrip() + "\n\n@Composable\ninternal fun obhodusActionGreen(): Color =\n    if (MaterialTheme.colorScheme.surfaceContainerLow.luminance() > .5f) Color(0xFF536900)\n    else ObhodusLime\n"
    def indicator(part):
        part = one(part, "val outline = if (selected) MaterialTheme.colorScheme.onSurface else gray",
                    "val outline = if (selected) ObhodusLime else gray")
        part = one(part, "            drawCircle(color = ObhodusLime.copy(alpha = alpha), radius = radius)\n            drawCircle(color = ObhodusInk.copy(alpha = alpha), radius = 4.dp.toPx())",
                    "            // No fill: the card surface shows through the selected ring.\n            drawCircle(color = ObhodusLime.copy(alpha = alpha), radius = 4.dp.toPx())")
        return part
    s = edit(s, "ObhodusChoiceIndicator", indicator)
    pending[p] = s

    p = root / (UI + "components/RoutingSettingsScreen.kt")
    s = p.read_text()
    def route(part):
        start = part.index("    var selectingRegion by remember { mutableStateOf(false) }")
        end = part.index("\n    Column(", start)
        dialog = part[start:end]
        assert "Dialog(onDismissRequest = { selectingRegion = false }" in dialog
        assert "availableModes.forEach { mode ->" in dialog
        assert "onChanged(settings.copy(mode = mode))" in dialog
        part = part[:start] + part[end+1:]
        start = part.index("            Column {\n                RoutingValueRow(")
        end = part.index("\n        if (providerCard", start)
        old = part[start:end]
        assert "onClick = { selectingRegion = true }" in old
        assert old.rstrip().endswith("}")
        new = """            Column(Modifier.selectableGroup()) {
                availableModes.forEach { mode ->
                    RoutingChoiceRow(
                        selected = settings.mode == mode,
                        icon = when (mode) {
                            RoutingMode.Global -> ObhodusPdfIcons.Globe
                            RoutingMode.BlockedOnly -> ObhodusPdfIcons.Filter
                            else -> ObhodusPdfIcons.Route
                        },
                        title = mode.localizedTitle(),
                        subtitle = mode.localizedSummary(),
                        enabled = enabled,
                        onClick = {
                            if (enabled && settings.mode != mode) onChanged(settings.copy(mode = mode))
                        }
                    )
                }
            }
        }
        Text(stringResource(Res.string.obhodus_pdf_reconnect),
            modifier = Modifier.padding(start = 8.dp, top = 8.dp, end = 8.dp),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant)"""
        part = part[:start] + new + part[end:]
        assert "selectingRegion" not in part
        assert part.count("onChanged(settings.copy(mode = mode))") == 1
        assert "CustomRulesCard(settings = settings" in part and "ProviderRoutingCardView(" in part
        return part
    s = edit(s, "RoutingSettingsScreen", route)
    # Delete the obsolete chevron row only if no other references exist.
    assert s.count("RoutingValueRow(") == 1
    a, b = span(s, "RoutingValueRow")
    prefix = s.rfind("@Composable", 0, a)
    assert s[prefix:a].strip() == "@Composable"
    s = s[:prefix] + s[b:].lstrip("\n")
    s = add_import(s, "androidx.compose.foundation.selection.selectableGroup")
    for imp, token in (
        ("androidx.compose.ui.window.Dialog", "Dialog("),
        ("androidx.compose.ui.window.DialogProperties", "DialogProperties("),
        ("androidx.compose.material3.AlertDialog", "AlertDialog("),
        ("multiplatform_app.sharedui.generated.resources.action_close", "Res.string.action_close"),
    ):
        if token not in s:
            s = drop_import(s, imp)
    pending[p] = s
    assert len(pending) == 4
    for p, s in pending.items():
        imports = re.findall(r"(?m)^import (.*)$", s)
        assert len(imports) == len(set(imports)), p
        assert s != p.read_text(), p
    for p, s in pending.items():
        p.write_text(s)
        print("OBHODUS_333_SETTINGS_SCOPE", p.relative_to(root))
    print("OBHODUS_333_SETTINGS_SOURCE PASS")

if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("use <fully prepared 332+333 app tree>, assertions enabled")
    apply(Path(sys.argv[1]))
