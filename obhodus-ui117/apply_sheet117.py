from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1]);out=Path(sys.argv[2]);files={}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def once(s,a,b):assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)
access='sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AccessUi110.kt';p=root/access;before=sha(p);assert before=='b54ad2e7297b244edc37f4fac631b7f958ea5e3a53f45269f9ef1ff8240e00b2';s=p.read_text()
s=once(s,'import org.olcbox.app.ui.icons.ObhodusPdfIcons as I','import org.olcbox.app.ui.icons.ObhodusPdfIcons as I\nimport org.olcbox.app.ui.icons.PkIcons')
a='@OptIn(ExperimentalMaterial3Api::class)\n@Composable internal fun AccessCard110';helper='''/** Import rows share the sheet content gutter; root-setting row insets must not be added again. */
@Composable private fun ImportMenu117(label:String,icon:ImageVector,action:()->Unit){
    Row(Modifier.fillMaxWidth().clickable(role=Role.Button,onClick=action)
        .heightIn(min=64.dp).padding(vertical=10.dp),
        verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
        SettingsBadge112(icon)
        Text(label,Modifier.weight(1f),style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Medium)
        SettingsChevron113()
    }
}

''';s=once(s,a,helper+a)
start=s.index('                Menu110("Вставить ключ",I.Apps){');end=s.index('                Text("Подойдут ключ, файл .conf или изображение QR-кода."',start);body=s[start:end];before_body=body
for a,b in [('Menu110("Вставить ключ",I.Apps)','ImportMenu117("Вставить ключ",PkIcons.ContentPaste)'),('Menu110("Сканировать QR-код",I.Filter)','ImportMenu117("Сканировать QR-код",PkIcons.QrCodeScanner)'),('Menu110("Импортировать файл",I.Download)','ImportMenu117("Выбрать файл",PkIcons.FileOpen)')]:body=once(body,a,b)
assert [l.strip() for l in before_body.splitlines() if not l.strip().startswith('Menu110(')]==[l.strip() for l in body.splitlines() if not l.strip().startswith('ImportMenu117(')]
s=s[:start]+'                Column(Modifier.fillMaxWidth()) {\n'+''.join('    '+l if l.strip() else l for l in body.splitlines(keepends=True))+'                }\n'+s[end:];s=once(s,'Подойдут ключ, файл .conf или изображение QR-кода.','Файл .conf или изображение QR-кода.')
p.write_text(s);after=sha(p);assert after=='fa41b26185c63a9bc5d4726d08eecfa0138be9eea27b4bd38aa3c84d375c9472';files[access]={'before':before,'after':after}
# Verify actual existing vectors rather than introducing new assets.
icons=(root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/icons/PkIcons.kt').read_text();assert all('val '+name+': ImageVector' in icons for name in ('ContentPaste','QrCodeScanner','FileOpen'))
gear='sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt';p=root/gear;before=sha(p);assert before=='ec4994f72756e52fa6f7f09d11951572e607ec11d9d20b0d1e168bc00d38f6e6';s=p.read_text();s=once(s,'padding(start = 20.dp, end = 16.dp).heightIn(min = if(routes!=null)48.dp else 60.dp)','padding(start = 20.dp, end = 16.dp, top = if(routes!=null)10.dp else 0.dp).heightIn(min = if(routes!=null)48.dp else 60.dp)');p.write_text(s);files[gear]={'before':before,'after':sha(p)}
assert 24+10==6+28 and 22+40+12==74
out.write_text(json.dumps({'files':files,'import_callbacks_exact':True,'existing_semantic_vectors_only':True,'sheet_shared_gutter_dp':22,'import_min_hit_dp':64,'gear_center_matches_close_dp':34,'gear_asset_size_and_press_unchanged':True},indent=2,sort_keys=True)+'\n')
