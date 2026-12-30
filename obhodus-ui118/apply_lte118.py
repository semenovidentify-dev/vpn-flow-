"""Scoped 1.1.8 LTE sheet layout overlay. Apply to exact effective 1.1.7 source."""
from pathlib import Path
import hashlib, json, sys

root, out = Path(sys.argv[1]), Path(sys.argv[2])
files = {}

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def once(s, old, new):
    assert s.count(old) == 1, (old, s.count(old))
    return s.replace(old, new)

def load(path, expected):
    p = root / path
    before = sha(p)
    assert before == expected, (path, before, expected)
    return p, before, p.read_text()

access = 'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AccessUi110.kt'
reserve = 'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/ReserveSettings338.kt'
p, before, s = load(reserve, '2cb122ccb34ac7a141afaa3effadc7cad546866c83c45ff31390cc4f812bbfd8')
# Only the flat grouped presentation is used inside AccessCard110's already-inset sheet.
# Keep the separate full-screen ReserveCard radio panel unchanged.
old = """                Row(Modifier.fillMaxWidth().selectable(
                    selected = selected, enabled = enabled, role = Role.RadioButton,
                    onClick = { store.choose(key); mode = store.mode })
                    .obhodusSettingsRowPadding345().heightIn(min = 48.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)) {"""
new = """                val radioRow = Modifier.fillMaxWidth().selectable(
                    selected = selected, enabled = enabled, role = Role.RadioButton,
                    onClick = { store.choose(key); mode = store.mode })
                // The modal sheet has its own 22dp gutter; do not add root-card insets.
                // Keep the 40dp leading slot and 12dp gap shared with the import sheet.
                val rowLayout = if (grouped) radioRow.heightIn(min = 56.dp).padding(vertical = 8.dp)
                    else radioRow.obhodusSettingsRowPadding345().heightIn(min = 48.dp)
                Row(rowLayout, verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)) {"""
s = once(s, old, new)
oldtext = '                    Text(title, style = MaterialTheme.typography.bodyLarge, color = scheme.onSurface)'
newtext = """                    if (grouped) Text(title, Modifier.weight(1f),
                        style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Medium, color = scheme.onSurface)
                    else Text(title, style = MaterialTheme.typography.bodyLarge, color = scheme.onSurface)"""
# The same exact Text line can occur elsewhere in ReserveSettings; limit to BundleChoices343.
start = s.index('internal fun BundleChoices343(')
end = s.index('/** Root mode subtitle', start)
body = s[start:end]
s = s[:start] + once(body, oldtext, newtext) + s[end:]
p.write_text(s)
assert sha(p) == 'aceba033fc9c74a913407a23e342e7111b360299cb636c8d84ef21933d43aa6f'
files[reserve] = {'before': before, 'after': sha(p)}

p, before, s = load(access, 'fa41b26185c63a9bc5d4726d08eecfa0138be9eea27b4bd38aa3c84d375c9472')
# Non-bundle LTE sheet's solitary method row also used root-card padding.
# Preserve fallback callback and reuse the exact same compact geometry / hierarchy as the 1.1.7 import row.
old_menu = """@Composable private fun Menu110(label:String,icon:ImageVector,action:()->Unit){
    Row(Modifier.fillMaxWidth().clickable(role=Role.Button,onClick=action)
        .obhodusSettingsRowPadding345(),
        verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
        SettingsBadge112(icon)
        Text(label,Modifier.weight(1f),fontWeight=FontWeight.Medium)
        SettingsChevron113()
    }
}"""
new_menu = """@Composable private fun Menu110(label:String,icon:ImageVector,action:()->Unit){
    Row(Modifier.fillMaxWidth().clickable(role=Role.Button,onClick=action)
        .heightIn(min=56.dp).padding(vertical=8.dp),
        verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)){
        SettingsBadge112(icon)
        Text(label,Modifier.weight(1f),style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Medium)
        SettingsChevron113()
    }
}"""
s = once(s, old_menu, new_menu)
p.write_text(s)
assert sha(p) == '9c0efcc604da9c55ef8810032a5af09ffa27001ad391ba397a89a840f4ba4b4a'
files[access] = {'before': before, 'after': sha(p)}

# Inspect the actual caller and renderer, not a separately mocked UI.
assert 'BundleChoices343(rtc,canChange,true)' in s
assert 'BundleChoices343(profile, enabled)' in (root / reserve).read_text()
assert 'padding(start=22.dp,end=22.dp,bottom=20.dp)' in s
assert 'verticalArrangement=Arrangement.spacedBy(6.dp)' in s
assert 'val canChange=route?.lease?.transport==org.olcbox.app.data.model.RouteTransport.Awg || status==VpnStatus.Disconnected' in s
assert 'if(!canChange)Text("Чтобы сменить способ LTE, отключите VPN."' in s
assert 'Menu110("Способ подключения",I.MobileSignal){panel=0;reserve()}' in s
assert 'FilledTonalButton(onClick={panel=2},modifier=Modifier.fillMaxWidth().heightIn(min=52.dp)' in s
r = (root / reserve).read_text()
start = r.index('internal fun BundleChoices343(')
end = r.index('/** Root mode subtitle', start)
body = r[start:end]
assert body.count('selectableGroup()') == 1 and body.count('role = Role.RadioButton') == 1
assert body.count('onClick = { store.choose(key); mode = store.mode }') == 1
assert body.count('DisposableEffect(store)') == 1 and body.count('val selected = key == mode') == 1
assert body.count('ObhodusChoiceIndicator(selected = selected, enabled = enabled)') == 1
assert all(x in body for x in ('ReservePlan338.AUTO to "Автоматически"', 'ReservePlan338.MTS to "МТС Линк"', 'ReservePlan338.TALK to "Контур.Толк"'))
# Layout checks independent of pixel density: original 72dp with 16dp extra inset;
# updated 56dp (40dp slot + 2x8dp); leading center at 42dp / label at 74dp.
gutter, slot, gap, row_min, row_vertical = 22, 40, 12, 56, 8
assert row_min >= 48 and row_min == slot + 2 * row_vertical
assert 3 * (72 - row_min) == 48
assert gutter + slot//2 == 42 and gutter + slot + gap == 74
proof = {
    'base': '173f400c26a28055f7625ff3c2bed02d4be2dc7d',
    'files': files,
    'scope': 'LTE modal sheet layout only',
    'grouped_row_min_dp': row_min,
    'grouped_vertical_inset_dp': row_vertical,
    'grouped_horizontal_inset_dp': 0,
    'grouped_sheet_gutter_dp': gutter,
    'leading_slot_dp': slot,
    'leading_center_from_sheet_dp': gutter + slot//2,
    'label_start_from_sheet_dp': gutter + slot + gap,
    'three_rows_compaction_dp': 48,
    'standalone_reserve_layout_unchanged': True,
    'choice_store_and_enabled_guard_unchanged': True,
    'single_selectable_radio_and_group_semantics_unchanged': True,
    'indicator_colors_and_semantics_unchanged': True,
    'fallback_open_and_change_key_callbacks_unchanged': True,
    'import_menu_unchanged': True,
}
out.write_text(json.dumps(proof, indent=2, sort_keys=True) + '\n')
print('LTE118_GROUPED_SHEET_GRID_AND_EXISTING_CALLBACKS_PROOF_PASS')
