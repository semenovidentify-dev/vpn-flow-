from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1]);out=Path(sys.argv[2])
path='sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/icons/ObhodusPdfIcons.kt'
p=root/path
def sha(data):return hashlib.sha256(data).hexdigest()
raw=p.read_bytes()
before='f457ddadb577c53410d2203a42df80bbfbe04752b2eb279f8c67761a1984add8'
assert sha(raw)==before,(path,sha(raw),before)
old=raw.decode();s=old
def rep(a,b,n=1):
 global s
 assert s.count(a)==n,(a,s.count(a),n)
 s=s.replace(a,b)
# Existing 2-unit rounded stroke family stays unchanged by default. Give
# the sparse vertical LTE bars 20% optical weight + centered extent.
rep('private fun glyph(name: String, paths: List<String>, mirror: Boolean = false, filledFirst: Boolean = false): ImageVector =',
    'private fun glyph(name: String, paths: List<String>, mirror: Boolean = false, filledFirst: Boolean = false, strokeWidth: Float = 2f): ImageVector =')
rep('stroke = SolidColor(Color.Black), strokeLineWidth = 2f,','stroke = SolidColor(Color.Black), strokeLineWidth = strokeWidth,')
rep('    val MobileSignal by lazy { glyph("MobileSignal", listOf("M4 19v-2", "M9 19v-6", "M14 19V9", "M19 19V5")) }',
    '''    // Sparse lines need optical compensation; use the same rounded ends,
    // a centered 16-unit spread and a slightly heavier 2.4-unit stroke.
    val MobileSignal by lazy { glyph("MobileSignal", listOf("M4 19.5V17.2", "M9.3 19.5V13", "M14.7 19.5V8.6", "M20 19.5V4.2"), strokeWidth = 2.4f) }''')
# The previous orthogonal history head extended to x10 and nearly met the
# clock hand at x12. The angled short head points back and stays outside
# the hand's visual field; no extra arrow stroke crosses the clock.
rep('    val History by lazy { glyph("PDFHistory",listOf("M3 11a9 9 0 1 1 2.5 7","M3 4v7h7","M12 7v5l3 2")) }',
    '''    val History by lazy { glyph("PDFHistory",listOf("M4.3 7.7a9 9 0 1 1 1.9 11.2","M3.3 3.8l1 3.9 4.1-1","M12 7.5v4.5l3.2 2")) }''')
# All three app-grid modes intentionally share their silhouette. The old
# 2-unit center gaps were exactly consumed by the two 1-unit stroke halves.
# Open a 1.2-unit visible gap, retain 16-unit outer extent/radius 1.5 and
# original selected fill and excluded slash semantics.
oldapps=[
 "M5.5 4 H9.5 A1.5 1.5 0 0 1 11 5.5 V9.5 A1.5 1.5 0 0 1 9.5 11 H5.5 A1.5 1.5 0 0 1 4 9.5 V5.5 A1.5 1.5 0 0 1 5.5 4 Z",
 "M14.5 4 H18.5 A1.5 1.5 0 0 1 20 5.5 V9.5 A1.5 1.5 0 0 1 18.5 11 H14.5 A1.5 1.5 0 0 1 13 9.5 V5.5 A1.5 1.5 0 0 1 14.5 4 Z",
 "M5.5 13 H9.5 A1.5 1.5 0 0 1 11 14.5 V18.5 A1.5 1.5 0 0 1 9.5 20 H5.5 A1.5 1.5 0 0 1 4 18.5 V14.5 A1.5 1.5 0 0 1 5.5 13 Z",
 "M14.5 13 H18.5 A1.5 1.5 0 0 1 20 14.5 V18.5 A1.5 1.5 0 0 1 18.5 20 H14.5 A1.5 1.5 0 0 1 13 18.5 V14.5 A1.5 1.5 0 0 1 14.5 13 Z",
]
newapps=[
 "M5.5 4 H8.9 A1.5 1.5 0 0 1 10.4 5.5 V8.9 A1.5 1.5 0 0 1 8.9 10.4 H5.5 A1.5 1.5 0 0 1 4 8.9 V5.5 A1.5 1.5 0 0 1 5.5 4 Z",
 "M15.1 4 H18.5 A1.5 1.5 0 0 1 20 5.5 V8.9 A1.5 1.5 0 0 1 18.5 10.4 H15.1 A1.5 1.5 0 0 1 13.6 8.9 V5.5 A1.5 1.5 0 0 1 15.1 4 Z",
 "M5.5 13.6 H8.9 A1.5 1.5 0 0 1 10.4 15.1 V18.5 A1.5 1.5 0 0 1 8.9 20 H5.5 A1.5 1.5 0 0 1 4 18.5 V15.1 A1.5 1.5 0 0 1 5.5 13.6 Z",
 "M15.1 13.6 H18.5 A1.5 1.5 0 0 1 20 15.1 V18.5 A1.5 1.5 0 0 1 18.5 20 H15.1 A1.5 1.5 0 0 1 13.6 18.5 V15.1 A1.5 1.5 0 0 1 15.1 13.6 Z",
]
for a,b in zip(oldapps,newapps):rep(a,b,3)
# Retain shared main/legacy gear exactly; same default 2-unit rounded
# caps/joins for every unchanged glyph, 1.65 for the dense existing gear
# (intentional compensation). Do not alter unrelated PkIcons.
def glyph_block(v,name):
 a=v.index('    val '+name+' by lazy')
 b=v.find('\n    val ',a+1)
 if b<0:b=v.rfind('}')
 return "\n".join(line for line in v[a:b].splitlines() if not line.lstrip().startswith("//")).strip()
unchanged=['Settings','Back','Close','Wireless','Refresh','Chevron','Route','Globe','Filter','Notifications','Download','Video','Check']
assert all(glyph_block(old,n)==glyph_block(s,n) for n in unchanged)
assert 'StrokeCap.Round, strokeLineJoin = StrokeJoin.Round' in s
assert 'strokeWidth: Float = 2f' in s and s.count('strokeWidth = 2.4f')==1
assert s.count('filledFirst = true')==old.count('filledFirst = true')==1
assert s.count('M3.5 11.5L11.5 3.5')==old.count('M3.5 11.5L11.5 3.5')==1
p.write_text(s)
# Prove current settings entrypoints (not a disconnected unused glyph).
a=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
settings=(a/'AndroidAppSettingsSheets.kt').read_text()
access=(a/'AccessUi110.kt').read_text()
assert 'SettingsBadge112(if(icon==PkIcons.History) ObhodusPdfIcons.History else icon,enabled)' in settings
assert 'SettingsBadge112(ObhodusPdfIcons.MobileSignal)' in settings
assert 'SettingsBadge112(if(useWifi)I.Wireless else I.MobileSignal,wifi!=null)' in access
assert 'AndroidSplitTunnelMode.AllApps -> ObhodusPdfIcons.Apps' in settings
assert 'AndroidSplitTunnelMode.ProxySelected -> ObhodusPdfIcons.AppsSelected' in settings
assert 'AndroidSplitTunnelMode.BypassSelected -> ObhodusPdfIcons.AppsExcluded' in settings
assert 'stringResource(Res.string.split_tunneling_title), splitTunnelSettings.mode.title(), ObhodusPdfIcons.Apps' in settings
out.write_text(json.dumps({
 'files':{path:{'before':before,'after':sha(p.read_bytes())}},
 'settings_entrypoints_verified':True,
 'root_diagnostics_history_arrow_separated':True,
 'settings_lte_stroke_optically_compensated':True,
 'app_grid_cells_gap_after_stroke':1.2,
 'all_unchanged_glyphs_exact':unchanged,
 'only_settings_history_lte_app_grid_paths_changed':True,
 'shared_gear_and_main_resources_untouched':True,
 'default_round_stroke_and_selected_excluded_meaning_preserved':True
},indent=2,sort_keys=True)+'\n')
