"""Exact .119 dark settings-only contrast and inherited content-color repair."""
from pathlib import Path
import hashlib,json,sys
root,out=map(Path,sys.argv[1:]);files={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def once(s,a,b):
 assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)
def load(path,h):
 p=root/path;before=sha(p);assert before==h,(path,before,h);return p,before,p.read_text()

access='sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AccessUi110.kt'
p,before,s=load(access,'9c0efcc604da9c55ef8810032a5af09ffa27001ad391ba397a89a840f4ba4b4a')
s=once(s,'import androidx.compose.ui.graphics.Color','import androidx.compose.ui.graphics.Color\nimport androidx.compose.ui.graphics.luminance')
s=once(s,'    val scheme=MaterialTheme.colorScheme\n    val rev by','    val scheme=MaterialTheme.colorScheme\n    // This row is hosted by a painted settings card, not a Material Surface.\n    val darkSettings=scheme.background.luminance()<.5f\n    val statusInk=if(darkSettings)scheme.onSurface else Color.Unspecified\n    val hintInk=if(darkSettings)scheme.onSurfaceVariant else Color.Unspecified\n    val rev by')
s=once(s,'Text(label,Modifier.weight(1f),style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.SemiBold)','Text(label,Modifier.weight(1f),style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.SemiBold,color=statusInk)')
s=once(s,'Text(if(wifi==false)"Нет ключа Wi-Fi" else "Нет ключа LTE",Modifier.weight(1f),style=MaterialTheme.typography.bodyMedium)','Text(if(wifi==false)"Нет ключа Wi-Fi" else "Нет ключа LTE",Modifier.weight(1f),style=MaterialTheme.typography.bodyMedium,color=hintInk)')
s=once(s,'Text("Проверьте сеть и повторите подключение.",Modifier.padding(16.dp))','Text("Проверьте сеть и повторите подключение.",Modifier.padding(16.dp),color=hintInk)')
p.write_text(s);assert sha(p)=='81464b6707562ccfd09137297f0e8a3736ccf733554573d9771dc88db1ae3d3a';files[access]={'before':before,'after':sha(p)}
assert 'BundleChoices343(rtc,canChange,true)' in s and 'Menu110("Способ подключения",I.MobileSignal){panel=0;reserve()}' in s
assert 'onClick={panel=2}' in s and 'if(!canChange)Text("Чтобы сменить способ LTE, отключите VPN."' in s
# Root card, all navigated pages and nested composables receive a readable default.
sheet='sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt'
p,before,s=load(sheet,'2b1824dc8094cd45ca4dcd448c2d2c515f16ca07af81e78f84e60893345f7d52')
s=once(s,'import androidx.compose.material3.MaterialTheme','import androidx.compose.material3.LocalContentColor\nimport androidx.compose.material3.MaterialTheme')
# Composable is imported exactly once; do not touch global AppTheme or home scope.
s=once(s,'import androidx.compose.runtime.Composable\n','import androidx.compose.runtime.Composable\nimport androidx.compose.runtime.CompositionLocalProvider\n')
s=once(s,'        MaterialTheme(colorScheme=glass) {\n        Column(','        MaterialTheme(colorScheme=glass) {\n        // background() does not install a content color. Scope the default to\n        // these Android settings only; keep light and the home tree untouched.\n        CompositionLocalProvider(LocalContentColor provides (if(dark)glass.onSurface else LocalContentColor.current)) {\n        Column(')
s=once(s,'        }\n        }\n    }\n}\n\ninternal enum class AppSettingsInitialRoute','        }\n        }\n        }\n    }\n}\n\ninternal enum class AppSettingsInitialRoute')
# Existing 44x26 track/20dp white thumb, colors and toggling semantics remain.
# Dark inactive outline and checked thumb rim needed contrast; preserve the light style exactly.
s=once(s,'    val rim = androidx.compose.ui.graphics.Color(0x1A637229)\n    Box(','    val dark = scheme.background.luminance()<.5f\n    val rim = if(dark && checked) scheme.onPrimary.copy(alpha=.80f) else androidx.compose.ui.graphics.Color(0x1A637229)\n    val trackBorder = if(checked) obhodusControlAccent() else if(dark) scheme.outline.copy(alpha=.85f) else scheme.outlineVariant\n    Box(')
s=once(s,'.border(1.dp, if (checked) obhodusControlAccent() else scheme.outlineVariant, CircleShape)','.border(1.dp, trackBorder, CircleShape)')
s=once(s,'    Icon(ObhodusPdfIcons.Chevron,description,tint=MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha=if(enabled).45f else .20f),modifier=Modifier.size(24.dp))','    val scheme=MaterialTheme.colorScheme\n    val dark=scheme.background.luminance()<.5f\n    val alpha=if(!enabled).20f else if(dark).60f else .45f\n    Icon(ObhodusPdfIcons.Chevron,description,tint=scheme.onSurfaceVariant.copy(alpha=alpha),modifier=Modifier.size(24.dp))')
p.write_text(s);assert sha(p)=='6e2de766bca5364f7987338b969c7fc1dbfd97dbb04c232da04915704e7aaa2a';files[sheet]={'before':before,'after':sha(p)}
# Source contrast math from exact .119 tokens. These assertions are not screenshots.
theme=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/theme/ObhodusColors.kt'
tokens=theme.read_text()
assert all(x in tokens for x in ('onSurface = Color(0xFFF7F7F9)','onSurfaceVariant = Color(0xFFC5C6CC)','outline = Color(0xFF94959D)','outlineVariant = Color(0xFF41434B)','ObhodusSmallLime = Color(0xFFC6E63A)','ObhodusInk = Color(0xFF17181C)','onPrimary = ObhodusInk'))
assert all(x in s for x in ('surface=if(dark)Color(0xFF26323C)','surfaceContainerLow=if(dark)Color(0xFF26323C)','surfaceContainerHighest=if(dark)Color(0xFF33404B)','LocalContentColor provides (if(dark)glass.onSurface else LocalContentColor.current)','val alpha=if(!enabled).20f else if(dark).60f else .45f','scheme.outline.copy(alpha=.85f)'))
def rgb(hexv):return tuple(bytes.fromhex(hexv))
def lum(rgb):
 c=[x/255 for x in rgb]
 return sum(k*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for k,x in zip((.2126,.7152,.0722),c))
def contrast(a,b):return (max(lum(a),lum(b))+.05)/(min(lum(a),lum(b))+.05)
def blend(a,b,alpha):return tuple(x*alpha+y*(1-alpha) for x,y in zip(a,b))
card,badge,primary,secondary,outline,outline_variant,lime,ink,white,black=map(rgb,('26323C','33404B','F7F7F9','C5C6CC','94959D','41434B','C6E63A','17181C','FFFFFF','000000'))
ratios={
 'previous_inherited_black_on_dark_card':contrast(black,card),
 'fixed_title_on_dark_card':contrast(primary,card),
 'hint_on_dark_card':contrast(secondary,card),
 'secondary_on_dark_badge':contrast(secondary,badge),
 'old_enabled_chevron':contrast(blend(secondary,card,.45),card),
 'new_enabled_chevron':contrast(blend(secondary,card,.60),card),
 'old_inactive_switch_border_card':contrast(outline_variant,card),
 'new_inactive_switch_border_card':contrast(blend(outline,card,.85),card),
 'new_inactive_switch_border_track':contrast(blend(outline,badge,.85),badge),
 'white_thumb_on_inactive_track':contrast(white,badge),
 'old_white_thumb_on_active_track':contrast(white,lime),
 'new_active_thumb_rim_on_lime_track':contrast(blend(ink,white,.80),lime),
}
assert ratios['previous_inherited_black_on_dark_card']<4.5
assert ratios['fixed_title_on_dark_card']>=7 and ratios['hint_on_dark_card']>=4.5 and ratios['secondary_on_dark_badge']>=4.5
assert ratios['old_enabled_chevron']<3<=ratios['new_enabled_chevron']
assert ratios['old_inactive_switch_border_card']<3<=ratios['new_inactive_switch_border_card'] and ratios['new_inactive_switch_border_track']>=3
assert ratios['old_white_thumb_on_active_track']<3<=ratios['new_active_thumb_rim_on_lime_track'] and ratios['white_thumb_on_inactive_track']>=3
proof={'base':'d1706251a16e051c4246f461dfef190ef9a638b1','files':files,'scope':'Android settings only','contrast_ratios':{k:round(v,3) for k,v in ratios.items()},'settings_local_content_color_dark_only':True,'all_access_status_states_explicit_dark_ink':True,'light_default_content_color_preserved':True,'light_switch_and_chevron_colors_unchanged':True,'dark_enabled_chevron_nontext_contrast':True,'dark_unchecked_switch_border_and_active_thumb_rim_contrast':True,'root_theme_tokens_and_home_unchanged':True,'settings_callbacks_and_layout_unchanged':True}
out.write_text(json.dumps(proof,indent=2,sort_keys=True)+'\n')
print('OBHODUS110_DARK_SETTINGS_SOURCE_AND_CONTRAST_PASS')
