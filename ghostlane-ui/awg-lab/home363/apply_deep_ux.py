#!/usr/bin/env python3
"""Confirmed UX defects, small scope. Route and transport policy unchanged."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src"
a=root/"androidMain/kotlin/org/olcbox/app/ui/activities"
def replace(path,old,new):
 s=path.read_text();assert s.count(old)==1,(str(path),old[:100],s.count(old))
 path.write_text(s.replace(old,new,1))
p=a/"YoutubeExperimentSettingsCard353.kt"
s=p.read_text();start=s.index("                val showMode = when (state.visibleMode) {");end=s.index("                if (state.togglePending",start)
p.write_text(s[:start]+"                val showMode = state.visibleMode != YoutubeLocalModeUi353.Disabled\n"+s[end:])
p=a/"AndroidAppSettingsSheets.kt"
replace(p,"        // Metadata is useful even if no VPN events have been recorded yet.","        Text(stringResource(Res.string.obhodus_error_journal_privacy),\n            style = MaterialTheme.typography.bodySmall, color = scheme.onSurfaceVariant)\n        Spacer(Modifier.height(8.dp))\n        // Metadata is useful even if no VPN events have been recorded yet.")
replace(p,'''        Text("Только на LTE", modifier = Modifier.weight(1f),
            style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
            color = scheme.onSurface)''','''        Column(Modifier.weight(1f)) {
            Text("Авто-LTE", style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                color = scheme.onSurface)
            Text("RTC по мобильной сети", style = MaterialTheme.typography.bodySmall, color = scheme.onSurfaceVariant)
        }''')
s=p.read_text();start=s.index("private fun RussianBypassPresetChips(");end=s.index("@Composable\nprivate fun RussianBypassInfoPill",start)
part=s[start:end];part=part.replace("    Row(\n","    Column(\n",1).replace("        horizontalArrangement = Arrangement.spacedBy(8.dp),\n        verticalAlignment = Alignment.CenterVertically","        verticalArrangement = Arrangement.spacedBy(6.dp),\n        horizontalAlignment = Alignment.Start",1)
s=s[:start]+part+s[end:]
start=s.index("private fun RussianBypassInfoPill");end=s.index("\n}",start)+2
part=s[start:end].replace("maxLines = 1,\n            overflow = TextOverflow.Ellipsis","maxLines = 3",1)
p.write_text(s[:start]+part+s[end:])
p=root/"commonMain/kotlin/org/olcbox/app/ui/components/RoutingSettingsScreen.kt"
s=p.read_text();start=s.index("internal fun FlowSettingsDetailHeader(");end=s.index("/** The one routing editor",start)
part=s[start:end].replace(".height(48.dp)",".heightIn(min = 48.dp)",1).replace("padding(horizontal = 44.dp)","padding(horizontal = 44.dp, vertical = 6.dp)",1).replace("maxLines = 1","maxLines = 2",1)
p.write_text(s[:start]+part+s[end:])
p=root/"commonMain/composeResources/values-ru/strings.xml"
s=p.read_text()
for old,new in [("Приложения в обход</string>","Приложения без VPN</string>"),("В обход Обходус: %1$s","Без VPN: %1$s"),("В обход: %1$s","Без VPN: %1$s"),("Нет приложений в обход Обходус","Нет исключённых приложений"),("Нет приложений в обход","Нет исключённых приложений"),("Через Обходус только %1$s","Через VPN: только %1$s"),("Сохранено для режима TUN","Применится в режиме VPN")]:
 assert old in s,old;s=s.replace(old,new,1)
p.write_text(s)
print("AWG_RC_363_DEEP_SETTINGS_COPY_AND_ACCESSIBILITY_APPLIED")
