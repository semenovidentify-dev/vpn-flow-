#!/usr/bin/env python3
"""313 after 3571: accurate per-app routing labels and continuous split group fill."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
root = Path(sys.argv[1])
pending = {}
p = root/"sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt"
s = p.read_text()
def one(s, old, new):
    assert s.count(old) == 1, (old, s.count(old))
    return s.replace(old, new, 1)
start = s.index("private fun SplitTunnelNoListCard() {")
end = s.index("\n}",start)+2
part = one(s[start:end], "stringResource(Res.string.split_no_list_needed) + \" · \" + stringResource(Res.string.split_same_route)", "stringResource(Res.string.split_no_list_needed)")
s = s[:start]+part+s[end:]
start = s.index("private fun SplitTunnelingSettingsContent(")
end = s.index("\n}",start)+2
part = one(s[start:end], "Column(Modifier.fillMaxWidth().clip(shape)) {", "Column(Modifier.fillMaxWidth().clip(shape).background(MaterialTheme.colorScheme.surfaceContainerLow)) {")
assert "onModeSelected(mode)" in part
s = s[:start]+part+s[end:]
# The group fill prevents an inset divider exposing the page background.
# Preserve callbacks, layout and radio semantics.
pending[p] = s
for locale, labels in {"values":{"split_no_list_needed":"No per-app exceptions","split_every_app_uses":"Routing rules apply to all apps"},"values-ru":{"split_no_list_needed":"Исключений по приложениям нет","split_every_app_uses":"Правила маршрутов для всех приложений"},"values-zh":{"split_no_list_needed":"没有按应用设置的例外","split_every_app_uses":"路由规则适用于所有应用"},"values-fa":{"split_no_list_needed":"استثنایی برای برنامه‌ها تعیین نشده است","split_every_app_uses":"قواعد مسیریابی برای همهٔ برنامه‌ها اعمال می‌شوند"}}.items():
    p = root/"sharedUI/src/commonMain/composeResources"/locale/"strings.xml"
    s = p.read_text()
    before = ET.fromstring(s)
    for k,v in labels.items():
        pat = r'(<string name="'+re.escape(k)+r'">)[^<]*(</string>)'
        s,n = re.subn(pat,lambda m:m[1]+v+m[2],s)
        assert n == 1,(locale,k,n)
    after = ET.fromstring(s)
    def catalog(v): return [(x.tag,x.get("name")) for x in v]
    assert catalog(before)==catalog(after)
    pending[p]=s
for p,s in pending.items():
    p.write_text(s)
print("OBHODUS_313_ROUTING_COPY PASS")
