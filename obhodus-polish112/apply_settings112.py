from pathlib import Path
import sys,hashlib,json
root=Path(sys.argv[1]);out=Path(sys.argv[2])
D=Path('sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities')
C=Path('sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/icons')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def swap(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a));return s.replace(a,b)
def change(name,fn):
 p=root/name;old=p.read_text();before=sha(p);new=fn(old);assert new!=old;p.write_text(new);return {'before':before,'after':sha(p)}
def sheets(s):
 a=s.index('        val dark = MaterialTheme.colorScheme.background.luminance() <= .5f',s.index('private fun PdfSettingsRow('));b=s.index('        Spacer(Modifier.width(12.dp))',a)
 s=s[:a]+'        SettingsBadge112(if(icon==PkIcons.History) ObhodusPdfIcons.History else icon,enabled)\n'+s[b:]
 s=swap(s,'                Text(value, style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant.copy(alpha = alpha))','                if(value.isNotBlank()) Text(value, style = MaterialTheme.typography.bodyMedium, color = scheme.onSurfaceVariant.copy(alpha = alpha))')
 a=s.index('        val dark = scheme.background.luminance() <= .5f',s.index('private fun SmartConnectionSettingsRow334()'));b=s.index('        Spacer(Modifier.width(12.dp))',a)
 s=s[:a]+'        SettingsBadge112(ObhodusPdfIcons.MobileSignal)\n'+s[b:]
 s=swap(s,'.obhodusSettingsRowPadding345().heightIn(min = 40.dp)', '.obhodusSettingsRowPadding345()')
 s=swap(s,'.obhodusSettingsRowPadding345()\n        .heightIn(min = 40.dp)', '.obhodusSettingsRowPadding345()')
 s=swap(s,'    padding(start = 8.dp, end = 16.dp, top = 12.dp, bottom = 12.dp)','    heightIn(min = 72.dp).padding(start = 16.dp, end = 16.dp, top = 12.dp, bottom = 12.dp)')
 return s+'''
@Composable
internal fun SettingsBadge112(icon:ImageVector,enabled:Boolean=true){
    val scheme=MaterialTheme.colorScheme
    Box(Modifier.size(40.dp).clip(RoundedCornerShape(14.dp)).background(scheme.surfaceContainerHighest),contentAlignment=Alignment.Center){
        Icon(icon,null,tint=scheme.onSurfaceVariant.copy(alpha=if(enabled)1f else .38f),modifier=Modifier.size(24.dp))
    }
}
'''
def yt(s):
 a=s.index('    val dark = MaterialTheme.colorScheme.background.luminance() <= .5f',s.index('private fun YoutubeSettingsBadge353()'));b=s.index('\n}',a)
 s=s[:a]+'    SettingsBadge112(ObhodusPdfIcons.Video)'+s[b:]
 return swap(s,'.obhodusSettingsRowPadding345()\n                .heightIn(min = 40.dp)','.obhodusSettingsRowPadding345()')
def update(s):
 s=swap(s,'.padding(start=16.dp,end=12.dp,top=14.dp,bottom=14.dp))', '.obhodusSettingsRowPadding345())')
 a=s.index('    Box(Modifier.size(40.dp).clip(RoundedCornerShape(14.dp)).background(scheme.surfaceContainerHighest)');b=s.index('    Spacer(Modifier.width(12.dp))',a)
 return s[:a]+'    SettingsBadge112(ObhodusPdfIcons.Download,!busy&&sourceReady!=null)\n'+s[b:]
def access(s):
 s=swap(s,'.heightIn(min=60.dp).padding(horizontal=4.dp,vertical=10.dp)', '.obhodusSettingsRowPadding345()')
 s=swap(s,'horizontalArrangement=Arrangement.spacedBy(14.dp)','horizontalArrangement=Arrangement.spacedBy(12.dp)')
 s=swap(s,'        Icon(icon,null,tint=MaterialTheme.colorScheme.onSurfaceVariant)','        SettingsBadge112(icon)')
 s=swap(s,'}.heightIn(min=72.dp).padding(horizontal=16.dp,vertical=12.dp),','}.obhodusSettingsRowPadding345(),')
 a=s.index('        Box(Modifier.size(40.dp).clip(RoundedCornerShape(14.dp))');b=s.index('        Text(label,Modifier.weight(1f)',a)
 s=s[:a]+'        SettingsBadge112(if(useWifi)I.Wireless else I.MobileSignal,wifi!=null)\n'+s[b:]
 return swap(s,'FilledTonalButton(onClick={panel=2},modifier=Modifier.fillMaxWidth().heightIn(min=52.dp)){Text("Изменить ключ")}','FilledTonalButton(onClick={panel=2},modifier=Modifier.fillMaxWidth().heightIn(min=52.dp),shape=RoundedCornerShape(16.dp),colors=ButtonDefaults.filledTonalButtonColors(containerColor=scheme.surfaceContainerHighest,contentColor=scheme.onSurface)){Text("Изменить ключ")}')
def icons(s):
 return swap(s,'    val Check by lazy', '''    val Video by lazy { glyph("PDFVideo",listOf("M5 5h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Z","M10 9l5 3-5 3Z")) }
    val History by lazy { glyph("PDFHistory",listOf("M3 11a9 9 0 1 1 2.5 7","M3 4v7h7","M12 7v5l3 2")) }
    val Check by lazy''')
mapping={D/'AndroidAppSettingsSheets.kt':sheets,D/'YoutubeExperimentSettingsCard353.kt':yt,D/'AwgUpdateSectionRc.kt':update,D/'AccessUi110.kt':access,C/'ObhodusPdfIcons.kt':icons}
expected={'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AccessUi110.kt': {'after': '7f8370248eb551acec50f6db52ca3c8bf8f5134b916fdf578d92fc86a437d170', 'before': 'fc2f5f1a36e6239a1a2f06ace64bd9bed0991866bd59f70662be2bbfa1369503'}, 'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt': {'after': '374a4822c3bfce313f21f935315a33fa88381ca894ac94767d7ed43dfd8a8952', 'before': 'ef0b563540300f27fd44b53f5fac79629a14ecda97d92f0a4e4606a3eb8ca8b3'}, 'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AwgUpdateSectionRc.kt': {'after': 'ed3888c0f1635ba99e33cede2e1274c8d3c864e9b50193407d13fe6336cc18fc', 'before': 'f56175ca6fe02164d0c21f105f9579debfac1460dcb680732607b35995a5523f'}, 'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/YoutubeExperimentSettingsCard353.kt': {'after': '2b1bae1394036fa05957c1e006a4f318ed464f26ae16d59cecd6976021d3edfa', 'before': '09c092b4521428bc35dcf838f32b0c34fe7ff5fd643e8b11ba15aadad58ec816'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/icons/ObhodusPdfIcons.kt': {'after': '5ca2ed75e034f752a0999774a2e86247ba9a84d38bee55c5cc69dcb9e857b96f', 'before': 'f3561f7063191ddaa303f5c0aa0735e484c54d9ba24bdc667e35c4e398f4496c'}}
for path,v in expected.items():assert sha(root/path)==v["before"],path
proof={str(p):change(p,f) for p,f in mapping.items()}
assert proof==expected
assert proof[str(D/'AccessUi110.kt')]['before']=='fc2f5f1a36e6239a1a2f06ace64bd9bed0991866bd59f70662be2bbfa1369503'
out.write_text(json.dumps({'settings_files':proof,'badge_dp':40,'badge_radius_dp':14,'icon_dp':24,'row_min_dp':72,'horizontal_dp':16,'vertical_dp':12,'key_button_neutral':True,'routing_unchanged':True},sort_keys=True,indent=2)+'\n')
print('OBHODUS112_SETTINGS_EXACT_SHARED_BADGE_ROW_STYLE_PASS')
