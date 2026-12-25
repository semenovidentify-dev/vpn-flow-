#!/usr/bin/env python3
"""Owner-approved minimal YouTube settings: label, Wi-Fi, switch, icon.
Keep explicit short privacy disclosure on enabling and actions, no polling or new jobs."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/YoutubeExperimentSettingsCard353.kt'
s=p.read_text()
def once(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a))
 s=s.replace(a,b,1)
once('import androidx.compose.material3.TextButton\n','import androidx.compose.material3.IconButton\nimport androidx.compose.material3.IconButtonDefaults\nimport androidx.compose.ui.platform.LocalContext\n')
once('    val state = binding.state\n','    val state = binding.state\n    val context = LocalContext.current\n')
once('''                        if (state.toggleEnabled && next != state.enabled) binding.onEnabledChange(next)''','''                        if (state.toggleEnabled && next != state.enabled) {
                            if (next) android.widget.Toast.makeText(context,
                                YoutubeExperimentCopy353.warning, android.widget.Toast.LENGTH_LONG).show()
                            binding.onEnabledChange(next)
                        }''')
once('''                if (state.togglePending || (state.enabled && state.visibleMode != YoutubeLocalModeUi353.LocalWifiActive)) {''','''                val showMode = when (state.visibleMode) {
                    YoutubeLocalModeUi353.Starting, YoutubeLocalModeUi353.Held,
                    YoutubeLocalModeUi353.NeedsConsent, YoutubeLocalModeUi353.Unavailable -> true
                    else -> false
                }
                if (state.togglePending || (state.enabled && showMode)) {''')
a=s.index('        Text(\n            YoutubeExperimentCopy353.warning,')
b=s.index('\n    }\n}',a)
s=s[:a]+'''        Row(Modifier.fillMaxWidth().padding(start = 68.dp, end = 12.dp, bottom = 4.dp),
            verticalAlignment = Alignment.CenterVertically) {
            val showState = state.strategyUpdate.busy || when (state.strategyUpdate) {
                YoutubeStrategyUpdateUi353.NoCompatible, YoutubeStrategyUpdateUi353.FailedRetained,
                YoutubeStrategyUpdateUi353.CancelledRetained, YoutubeStrategyUpdateUi353.StorageUnavailable,
                YoutubeStrategyUpdateUi353.RolledBack -> true
                else -> false
            }
            if (showState) {
                Text(YoutubeExperimentCopy353.strategy(state), modifier = Modifier.weight(1f),
                    style = MaterialTheme.typography.bodySmall, color = secondary)
            } else Spacer(Modifier.weight(1f))
            IconButton(
                enabled = state.updateEnabled,
                onClick = {
                    if (state.updateEnabled) {
                        android.widget.Toast.makeText(context,
                            "Откроется YouTube. Запустите видео.", android.widget.Toast.LENGTH_SHORT).show()
                        binding.onUpdateStrategies()
                    }
                },
                modifier = Modifier.size(48.dp),
                colors = IconButtonDefaults.iconButtonColors(contentColor = obhodusSettingsIconColor()),
            ) {
                Icon(ObhodusPdfIcons.Refresh,
                    contentDescription = if (state.updateEnabled) "Обновить стратегию" else
                        if (!state.enabled) "Обновление: включите режим" else
                            "Обновление доступно по Wi-Fi",
                    modifier = Modifier.size(20.dp))
            }
        }'''+s[b:]
assert s.count('binding.onEnabledChange(next)')==1 and s.count('binding.onUpdateStrategies()')==1
assert s.count('YoutubeExperimentCopy353.warning')==1
assert 'TextButton(' not in s and 'Последнее обновление' not in s
p.write_text(s)
print('OBHODUS_359_MINIMAL_YOUTUBE_SOURCE_PASS')
