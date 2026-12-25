#!/usr/bin/env python3
"""Owner-approved presentation-only polish on the exact composed app."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/'sharedUI/src'
common=root/'commonMain/kotlin/org/olcbox/app/ui'
android=root/'androidMain/kotlin/org/olcbox/app/ui/activities'
def once(s,a,b):
    if s.count(a)!=1: raise RuntimeError(f'expected one anchor: {a[:100]!r} got {s.count(a)}')
    return s.replace(a,b,1)
p=common/'features/home/HomeScreenContent.kt'
s=p.read_text()
s=once(s,'import org.olcbox.app.ui.theme.ObhodusInk\n','import org.olcbox.app.ui.theme.ObhodusInk\nimport org.olcbox.app.ui.theme.obhodusSettingsIconColor\n')
s=once(s,'tint = MaterialTheme.colorScheme.onSurface.copy(alpha = if (gearPressed.value) .75f else 1f),','tint = obhodusSettingsIconColor().let { if (gearPressed.value) it.copy(alpha = it.alpha * .75f) else it },')
p.write_text(s)
p=common/'icons/ObhodusPdfIcons.kt'
s=p.read_text()
s=once(s,'strokeLineWidth = 1.9f, strokeLineCap','strokeLineWidth = 1.65f, strokeLineCap')
s=once(s,'    val Chevron by lazy', '    val Refresh by lazy { glyph("PDFRefresh", listOf("M20 4v6h-6", "M4 20v-6h6", "M4.5 9a8 8 0 0 1 13.3-3.3L20 10", "M19.5 15a8 8 0 0 1-13.3 3.3L4 14")) }\n    val Chevron by lazy')
p.write_text(s)
p=android/'AndroidMainScreen.kt'
s=p.read_text()
start=s.index('                    Spacer(Modifier.height(12.dp))\n                    androidx.compose.material3.Button(\n                            onClick = {\n                                importing = true\n                                viewModel.onReplaceActiveFromClipboard(')
end=s.index('                    ) { Text("Заменить", fontWeight = FontWeight.Medium) }',start)+len('                    ) { Text("Заменить", fontWeight = FontWeight.Medium) }')
old=s[start:end]
callback=old[old.index('                            onClick = {'):old.index('                            shape =')]
new='''                    Row(
                        Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
                            .background(scheme.surfaceContainerLow).padding(horizontal = 16.dp, vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text("Ключ подключения", modifier = Modifier.weight(1f),
                            style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold),
                            color = scheme.onSurface)
                        androidx.compose.material3.TextButton(
'''+callback+'''                            modifier = Modifier.heightIn(min = 48.dp),
                            colors = androidx.compose.material3.ButtonDefaults.textButtonColors(
                                contentColor = scheme.onSurfaceVariant)
                        ) { Text("Заменить ключ", fontWeight = FontWeight.Medium) }
                    }
                    Spacer(Modifier.height(18.dp))
'''
s=s[:start]+s[end:]
s=once(s,'                    val bundleProfile343 = selected.config?.normalized()\n',new+'                    val bundleProfile343 = selected.config?.normalized()\n')
p.write_text(s)
p=android/'AndroidAppSettingsSheets.kt'
s=p.read_text()
s=once(s,'''                SmartConnectionSettingsRow334()
            }
            if (youtubeSettings != null) {
                Spacer(Modifier.height(12.dp))
                YoutubeExperimentSettingsCard353(youtubeSettings)
            }''','''                SmartConnectionSettingsRow334()
                if (youtubeSettings != null) {
                    Spacer(Modifier.height(6.dp))
                    YoutubeExperimentSettingsCard353(youtubeSettings, embedded = true)
                }
            }''')
p.write_text(s)
p=android/'YoutubeExperimentSettingsCard353.kt'
s=p.read_text()
for i in ('androidx.compose.material.icons.Icons','androidx.compose.material.icons.outlined.Refresh','androidx.compose.runtime.remember','java.text.DateFormat','java.util.Date'):
    s=once(s,f'import {i}\n','')
s=once(s,'import org.olcbox.app.ui.theme.obhodusSettingsIconColor','import org.olcbox.app.ui.icons.ObhodusPdfIcons\nimport org.olcbox.app.ui.theme.obhodusSettingsIconColor')
s=once(s,'    modifier: Modifier = Modifier,\n','    modifier: Modifier = Modifier,\n    embedded: Boolean = false,\n')
start=s.index('    val applied = remember(')
end=s.index('        Row(',start)
s=s[:start]+'''    Column(
        modifier.fillMaxWidth().then(
            if (embedded) Modifier else Modifier.clip(RoundedCornerShape(20.dp))
                .background(scheme.surfaceContainerLow)
        ),
    ) {
'''+s[end:]
s=once(s,'if (state.enabled || state.togglePending) {','if (state.togglePending || (state.enabled && state.visibleMode != YoutubeLocalModeUi353.LocalWifiActive)) {')
s=once(s,'modifier = Modifier.padding(start = 16.dp, end = 16.dp, bottom = 4.dp),','modifier = Modifier.padding(start = 68.dp, end = 16.dp, bottom = 2.dp),')
s=once(s,'Column(Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, bottom = 14.dp))','Column(Modifier.fillMaxWidth().padding(start = 56.dp, end = 16.dp, bottom = 10.dp))')
s=once(s,'                modifier = Modifier.heightIn(min = 48.dp),','                modifier = Modifier.heightIn(min = 48.dp),\n                colors = androidx.compose.material3.ButtonDefaults.textButtonColors(contentColor = obhodusSettingsIconColor()),')
s=once(s,'Icon(Icons.Outlined.Refresh, contentDescription = null, modifier = Modifier.size(18.dp))','Icon(ObhodusPdfIcons.Refresh, contentDescription = null, modifier = Modifier.size(18.dp))')
s=once(s,'state.strategyUpdate != YoutubeStrategyUpdateUi353.NotUpdated || applied != null','state.strategyUpdate != YoutubeStrategyUpdateUi353.NotUpdated')
start=s.index('            Text(\n                "Последнее обновление: "')
end=s.index('                Text(\n                    hint,',start)
s=s[:start]+'''            YoutubeExperimentCopy353.updateHint(state)?.takeIf { state.enabled }?.let { hint ->
'''+s[end:]
p.write_text(s)
p=android/'YoutubeExperimentUiState353.kt'
s=p.read_text()
s=once(s,'const val subtitle = "Эксперимент · только по Wi-Fi"','const val subtitle = "Только по Wi-Fi"')
s=once(s,'const val warning = "YouTube может видеть ваш реальный IP. Результат зависит от региона и провайдера; VPN на роутере может сохранить зарубежный IP."','const val warning = "YouTube может видеть ваш реальный IP. Результат зависит от региона."')
s=once(s,'const val update = "Обновить стратегии"','const val update = "Обновить"')
p.write_text(s)
print('OBHODUS_358_COMPACT_SETTINGS_SOURCE_PASS')
