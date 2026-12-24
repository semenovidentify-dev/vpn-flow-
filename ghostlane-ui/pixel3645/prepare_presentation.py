#!/usr/bin/env python3
"""345 scoped presentation: single-line mode, matched root row grid, detail
radio-first with one replace action, and external manager browser handoff."""
from pathlib import Path
import re,sys
ROOT=Path(sys.argv[1]).resolve()
BASE=ROOT/"sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities"
DRAWABLE=ROOT/"sharedUI/src/commonMain/composeResources/drawable"
def one(s,a,b):
    assert s.count(a)==1,(a[:140],s.count(a))
    return s.replace(a,b,1)
def patchfn(s,signature,fn):
    a=s.index(signature)
    b=s.index("\n}",a)+2
    return s[:a]+fn(s[a:b])+s[b:]
def rowpad(s):
    # use same row token in the account, toggle and menu
    pat=r"\.padding\([^()\n]*\)"
    m=re.search(pat,s)
    assert m, s[:400]
    return s[:m.start()]+".obhodusSettingsRowPadding345()"+s[m.end():]

p=BASE/"AndroidMainScreen.kt"
s=p.read_text()
a=s.index("    if (selected != null) {",s.index("private fun ObhodusSettingsServers("))
b=s.index("    if (selected != null && accountOpen342)",a)
part=s[a:b]
# Account has one click target and its own trailing label. Use the same
# 8/16/12dp row token as the lower list/toggle, not the card outer edge.
start=part.index("Row(Modifier.fillMaxWidth().clickable")
end=part.index("verticalAlignment = Alignment.CenterVertically",start)
part=part[:start]+rowpad(part[start:end])+part[end:]
k=part.index("            Column(")
j=part.index("            Text(\"Настроить\",",k)
old=part[k:j]
assert "ReserveModeLabel344(profile)" in old and "locationDisplayParts(selected)" in old
part=part[:k]+'''            val mode345 = selected.config?.let { org.olcbox.app.vpn.ReserveModeLabel344(it) } ?: "Подключение"
            Text(mode345, modifier = Modifier.weight(1f),
                style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                color = scheme.onSurface, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Spacer(Modifier.size(8.dp))
'''+part[j:]
assert part.count('Text("Настроить",')==1
s=s[:a]+part+s[b:]
a=s.index("    if (selected != null && accountOpen342)")
b=s.index("    if (locations.isEmpty()) Column(",a)
part=s[a:b]
c=part.index("                    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(scheme.surfaceContainerLow)")
d=part.index("                    val bundleProfile343",c)
old=part[c:d]
f=old.index("androidx.compose.material3.TextButton(")
g=old.index('Text("Заменить", fontWeight = FontWeight.Medium) }',f)+len('Text("Заменить", fontWeight = FontWeight.Medium) }')
button=old[f:g]
assert "expectedId = selected.storageId" in button and "onComplete = {" in button and "onError = {" in button and "onImported()" in button
button=one(button,"androidx.compose.material3.TextButton(","androidx.compose.material3.Button(")
button=one(button,"modifier = Modifier.heightIn(min = 48.dp)","modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)")
col=button.index("colors = ")
last=button.rindex(') { Text("Заменить",')
button=button[:col]+'''colors = androidx.compose.material3.ButtonDefaults.buttonColors(
                            containerColor = org.olcbox.app.ui.theme.ObhodusLime,
                            contentColor = org.olcbox.app.ui.theme.ObhodusInk,
                            disabledContainerColor = scheme.surfaceContainerHighest,
                            disabledContentColor = scheme.onSurfaceVariant.copy(alpha = .38f)
                        )
                    '''+button[last:]
part=part[:c]+part[d:]
# Insert after radio/fallback mode controls, before column close.
tail="\n                }\n            }\n        }\n    }\n"
assert part.endswith(tail),part[-300:]
part=part[:-len(tail)]+"\n                    "+button+tail
assert "locationDisplayParts(selected)" not in part
assert part.index("BundleChoices343") < part.index('Text("Заменить"')
assert part.count("expectedId = selected.storageId")==1
s=s[:a]+part+s[b:]
p.write_text(s)

p=BASE/"AndroidAppSettingsSheets.kt"
s=p.read_text()
PAD=".padding(start = 8.dp, end = 16.dp, top = 12.dp, bottom = 12.dp)"
def smart(t):
    t=one(t,PAD,".obhodusSettingsRowPadding345()")
    t=one(t,'''        Column(Modifier.weight(1f)) {
            Text("Только мобильная сеть",
                style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                color = scheme.onSurface)
            Text("VPN автоматически на LTE",
                style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant)
        }''','''        Text("Только на LTE", modifier = Modifier.weight(1f),
            style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
            color = scheme.onSurface)''')
    assert "SmartConnectionControl334.arm(context)" in t and "SmartConnectionControl334.disarm(context)" in t
    return t
s=patchfn(s,"private fun SmartConnectionSettingsRow334(",smart)
def menu(t):
    t=one(t,PAD,".obhodusSettingsRowPadding345()")
    t=one(t,"enabled: Boolean, onClick: () -> Unit)", "enabled: Boolean, valueOnRight: Boolean, onClick: () -> Unit)")
    a=t.index("        Column(Modifier.weight(1f)) {")
    b=t.index("\n        }",a)+len("\n        }")
    existing=t[a:b]
    assert "Text(title," in existing and "Text(value," in existing
    t=t[:a]+'''        if (valueOnRight) {
            Text(title, modifier = Modifier.weight(1f),
                style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                color = scheme.onSurface.copy(alpha = alpha))
            Spacer(Modifier.width(8.dp))
            Text(value, style = MaterialTheme.typography.bodyMedium,
                color = scheme.onSurfaceVariant.copy(alpha = alpha))
        } else {
'''+ "\n".join("    "+l for l in existing.splitlines())+'''
        }'''+t[b:]
    return t
s=patchfn(s,"private fun PdfSettingsRow(",menu)
# Keep all prior positional callbacks on the original five-argument overload.
s+='''
@Composable
private fun PdfSettingsRow(title: String, value: String, icon: ImageVector, enabled: Boolean, onClick: () -> Unit) =
    PdfSettingsRow(title, value, icon, enabled, false, onClick)
'''
a=s.index("PdfSettingsRow(stringResource(Res.string.updates_title),")
b=s.index("\n                }",a)+len("\n                }")
old=s[a:b]
assert "https://google.com" in old and "ObhodusPdfIcons.Download" in old,old
s=s[:a]+'''PdfSettingsRow("Панель управления",
                    CurrentAppInfo.value.version.removePrefix("v"),
                    ObhodusPdfIcons.Download, true, valueOnRight = true) {
                    try {
                        context.startActivity(android.content.Intent(android.content.Intent.ACTION_VIEW,
                            android.net.Uri.parse("https://31.77.12.17/"))
                            .addCategory(android.content.Intent.CATEGORY_BROWSABLE))
                    } catch (_: Exception) {
                        android.widget.Toast.makeText(context,
                            "Не удалось открыть панель управления", android.widget.Toast.LENGTH_SHORT).show()
                    }
                }'''+s[b:]
assert "https://google.com" not in s
s+='''
/** Shared leading, vertical, and trailing insets for all root settings rows. */
internal fun Modifier.obhodusSettingsRowPadding345(): Modifier =
    padding(start = 8.dp, end = 16.dp, top = 12.dp, bottom = 12.dp)
'''
p.write_text(s)

# Preserve the existing tinted tile; replace only the line-art path inside.
for name in ("obhodus_menu_updates.xml","obhodus_menu_updates_dark.xml"):
    p=DRAWABLE/name
    s=p.read_text()
    old="M16 7.2v13.2m-5.3-5.3 5.3 5.3 5.3-5.3M7.9 22.3v1.3a1.2 1.2 0 0 0 1.2 1.2h13.8a1.2 1.2 0 0 0 1.2-1.2v-1.3"
    new="M8 9h6m4 0h6M14 6.5v5M8 16h11m4 0h1M19 13.5v5M8 23h3m4 0h9M11 20.5v5"
    p.write_text(one(s,old,new))
print("OBHODUS_345_PRESENTATION_SOURCE PASS")
