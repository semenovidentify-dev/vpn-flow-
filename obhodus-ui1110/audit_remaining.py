"""Read-only proof for every reachable settings component reviewed on .119."""
from pathlib import Path
import sys,hashlib
root=Path(sys.argv[1])
a='sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/'
c='sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/'
v='sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/'
t='sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/theme/'
files={
 a+'AndroidMainScreen.kt':('6753ede9e6e23f8b6083a1cfc233f29cfcc29334e1b6c2bec7574928b8ac6cc0',('AppSettingsSheet(','AccessCard110(room110','ReserveCard338(it')),
 a+'TransportRoutes.kt':('97fcbd5c7393d4f1f314df6ab470bf68bfddc5af6869dd489dac9d7368ca3cfc',('if (selected) ObhodusLime else Color.Transparent','if (selected) Color(0xFF35451E) else colors.onSurface','color = colors.onSurfaceVariant','color = colors.error')),
 a+'AwgUpdateSectionRc.kt':('56d9092d32b174deff74179dff994c210e48845629fdfb4042efd95ec4f58d14',('Surface(modifier=Modifier.fillMaxWidth(),color=scheme.surfaceContainerLow','color=scheme.onSurface','color=scheme.onSurfaceVariant','if(busy)Text(action','AlertDialog(')),
 a+'YoutubeExperimentSettingsCard353.kt':('2b1bae1394036fa05957c1e006a4f318ed464f26ae16d59cecd6976021d3edfa',('color = scheme.onSurface','val secondary = scheme.onSurfaceVariant','contentColor = scheme.onSurface','SmartConnectionSwitch334(state.enabled)')),
 a+'AwgSettingsCardLab.kt':('1aee0601fccb630443a21ec8bf72efcbed64c08937905297e7c09ecd82d30459',('if (configured == true) ObhodusLime else scheme.surfaceContainerHighest','if (configured == true) Color(0xFF35451E) else scheme.onSurfaceVariant','color = scheme.onSurface','color = scheme.onSurfaceVariant')),
 a+'QrScannerActivity.kt':('f46ee0eac91fc4dc0028a49d6474eddccbe1f957a0dca942840ebed28d04e068',('color = MaterialTheme.colorScheme.onSurface','color = MaterialTheme.colorScheme.onSurfaceVariant','tint = MaterialTheme.colorScheme.onSecondaryContainer')),
 c+'components/RoutingSettingsScreen.kt':('a42c862b03cd3d3a07ae9b8b318bd5740357b91902a340199e55157a0cb6d782',('color = MaterialTheme.colorScheme.onSurface','color = MaterialTheme.colorScheme.onSurfaceVariant','LocalPkPalette.current.textDim','containerColor = ObhodusLime, contentColor = ObhodusInk')),
 c+'components/SubscriptionSettingsScreen.kt':('007a3bab702e1ca37d76e8246088cf51de196db2663ccd4e5979051b7e336c2b',('SubscriptionSettingsScreen(','MaterialTheme.colorScheme.onSurface','MaterialTheme.colorScheme.onSurfaceVariant')),
 c+'theme/ObhodusColors.kt':('4392da58077764f05114f465f8e5459e01b22da63d13c79f85274aec7bc4cbf0',('onSurface = Color(0xFFF7F7F9)','onSurfaceVariant = Color(0xFFC5C6CC)','error = Color(0xFFFFB4AB)')),
 c+'theme/FlowSystemPalette.kt':('2d682c525a54bf659f234542ec33e29d9956b0456322a9dba2dcd8c87d03efff',('success = s.primary','warning = s.tertiary, danger = s.error','textDim = s.onSurfaceVariant, textMuted = s.onSurfaceVariant')),
 t+'Theme.android.kt':('24e1a028f4ccda4e4875459d89cc65bdc68b970cd706a30571e8b85fb100c555',('if (dark) ObhodusDark else ObhodusLight','flowSystemPalette(scheme)','LocalPkPalette provides palette')),
 c+'features/home/components/LogsSheet.kt':('ac4c4f59470bb7fb23765679f142635b992d5f4209d443db8afe89a5a60f88dc',('color = getLogColor(log)','-> pk.danger','-> pk.success','-> pk.warning','else -> MaterialTheme.colorScheme.onSurfaceVariant')),
 v+'ReserveSettings338.kt':('aceba033fc9c74a913407a23e342e7111b360299cb636c8d84ef21933d43aa6f',('Surface(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(20.dp)','style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Medium, color = scheme.onSurface','scheme.onSurfaceVariant','ObhodusChoiceIndicator(selected = selected, enabled = enabled)'))
}
for path,(expected,checks) in files.items():
 p=root/path;data=p.read_bytes();assert hashlib.sha256(data).hexdigest()==expected,path
 s=data.decode('utf-8')
 for x in checks:assert x in s,(path,x)
s=(root/a/'AndroidAppSettingsSheets.kt').read_text()
assert hashlib.sha256(s.encode()).hexdigest()=='6e2de766bca5364f7987338b969c7fc1dbfd97dbb04c232da04915704e7aaa2a'
for x in ('LocalContentColor provides (if(dark)glass.onSurface else LocalContentColor.current)','AppSettingsRoute.Routing','AppSettingsRoute.SplitTunneling','AppSettingsRoute.AppList','AppSettingsRoute.ErrorJournal','AppSettingsRoute.Updates','AppSettingsRoute.SubscriptionsSharing','AppSettingsRoute.SubscriptionOptions','PdfSettingsRow("Панель управления"','ACTION_APP_NOTIFICATION_SETTINGS','color = scheme.onSurface.copy(alpha = alpha)','color = scheme.onSurfaceVariant.copy(alpha = alpha)','color = scheme.secondaryContainer else scheme.surfaceContainerLow','OutlinedTextField(','AlertDialog(','ObhodusErrorJournal('):
 if x=='color = scheme.secondaryContainer else scheme.surfaceContainerLow':x='containerColor = if (selected) scheme.secondaryContainer else scheme.surfaceContainerLow'
 assert x in s,x
print('OBHODUS110_ALL_REMAINING_SETTINGS_EXACT_SOURCE_AUDIT_PASS',len(files),'unchanged files')
