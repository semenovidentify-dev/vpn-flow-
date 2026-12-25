from pathlib import Path
import hashlib
import sys

root=Path(sys.argv[1])
base=root/"sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities"
card=base/"YoutubeExperimentSettingsCard353.kt"
sheet=base/"AndroidAppSettingsSheets.kt"
state=base/"YoutubeExperimentUiState353.kt"
expected={
 card:"92e435394bc9de99b728947f36f7ac4d7672efda086413aa329189b7c940cad3",
 sheet:"d4d5f548e09a34f92448e0e59ce3ced1949dcb36fb36b21ea6e106b626c36b9e",
 state:"b7d38b9407dd2ebd2f507a05933948f8bc86b483c65b0daf2bfcc450bb0f1f60",
}
for p,d in expected.items():
 assert hashlib.sha256(p.read_bytes()).hexdigest()==d, f"Unexpected 359 source: {p.name}"
def replace(s,old,new):
 assert s.count(old)==1,old
 return s.replace(old,new,1)
s=card.read_text()
s=replace(s,"import androidx.compose.material3.IconButton\nimport androidx.compose.material3.IconButtonDefaults","import androidx.compose.material3.FilledTonalButton\nimport androidx.compose.material3.ButtonDefaults")
s=replace(s,"import org.olcbox.app.ui.theme.obhodusSettingsIconColor\n","")
start=s.index("        Row(Modifier.fillMaxWidth().padding(start = 68.dp")
end=s.index("\n    }\n}",start)
s=s[:start]+'''        // A disabled mode cannot update a strategy; omit the entire
        // secondary action and its spacing rather than drawing a dead button.
        if (state.enabled) {
            Column(Modifier.fillMaxWidth().padding(start = 14.dp, end = 14.dp, bottom = 12.dp)) {
                val showState = state.strategyUpdate.busy || when (state.strategyUpdate) {
                    YoutubeStrategyUpdateUi353.NoCompatible, YoutubeStrategyUpdateUi353.FailedRetained,
                    YoutubeStrategyUpdateUi353.CancelledRetained, YoutubeStrategyUpdateUi353.StorageUnavailable,
                    YoutubeStrategyUpdateUi353.RolledBack -> true
                    else -> false
                }
                if (showState) {
                    Text(YoutubeExperimentCopy353.strategy(state),
                        modifier = Modifier.padding(start = 4.dp, end = 4.dp, bottom = 6.dp),
                        style = MaterialTheme.typography.bodySmall, color = secondary)
                }
                FilledTonalButton(
                    enabled = state.updateEnabled,
                    onClick = {
                        if (state.updateEnabled) {
                            android.widget.Toast.makeText(context,
                                "Откроется YouTube. Запустите видео.", android.widget.Toast.LENGTH_SHORT).show()
                            binding.onUpdateStrategies()
                        }
                    },
                    modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
                    shape = RoundedCornerShape(16.dp),
                    colors = ButtonDefaults.filledTonalButtonColors(
                        containerColor = scheme.surfaceContainerHighest,
                        contentColor = scheme.onSurface,
                        disabledContainerColor = scheme.surfaceContainer,
                        disabledContentColor = secondary,
                    ),
                ) {
                    Icon(ObhodusPdfIcons.Refresh, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Обновить YouTube без рекламы", style = MaterialTheme.typography.labelLarge)
                }
            }
        }'''+s[end:]
assert s.count("binding.onUpdateStrategies()")==1
assert s.count("binding.onEnabledChange(next)")==1
t=sheet.read_text()
t=replace(t,'''                if (youtubeSettings != null) {
                    Spacer(Modifier.height(6.dp))
                    YoutubeExperimentSettingsCard353(youtubeSettings, embedded = true)
                }
            }
            Spacer(Modifier.height(24.dp))''','''            }
            if (youtubeSettings != null) {
                Spacer(Modifier.height(24.dp))
                YoutubeExperimentSettingsCard353(youtubeSettings)
            }
            Spacer(Modifier.height(24.dp))''')
card.write_text(s)
sheet.write_text(t)
assert hashlib.sha256(state.read_bytes()).hexdigest()==expected[state]
print("OBHODUS_360_YOUTUBE_CARD_SCOPE PASS: only two presentation files, independent card, conditional action, callbacks unchanged")
