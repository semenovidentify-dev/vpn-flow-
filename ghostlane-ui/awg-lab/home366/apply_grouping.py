#!/usr/bin/env python3
"""36.0.6: visually group existing LTE and Wi-Fi sections into exactly two cards."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src/androidMain/kotlin/org/olcbox/app"
def replace(s,old,new,path):
    assert s.count(old)==1,(str(path),old[:100],s.count(old))
    return s.replace(old,new,1)
a=root/"ui/activities/AndroidMainScreen.kt"
s=a.read_text()
start=s.index('title = "Подключения",',s.index("private fun ObhodusSettingsServers("))
end=s.index('                    AwgSettingsCardLab()',start)
section=s[start:end]
section=replace(section,'''                    Row(
                        Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
                            .background(scheme.surfaceContainerLow).padding(horizontal = 16.dp, vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {''','''                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp))
                        .background(scheme.surfaceContainerLow)) {
                    Row(
                        Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {''',a)
section=replace(section,'''                    Spacer(Modifier.height(18.dp))
                    val bundleProfile343 = selected?.config?.normalized()
                    if (bundleProfile343?.bundleKtalkRoom != null) {
                        org.olcbox.app.vpn.BundleChoices343(bundleProfile343, enabled && !importing)
                    } else if (selected?.config?.normalized()?.let(org.olcbox.app.vpn.ReservePlan338::eligible) == true) {''','''                    val bundleProfile343 = selected?.config?.normalized()
                    val bundleEligible366 = bundleProfile343?.let(org.olcbox.app.vpn.ReservePlan338::eligible) == true
                    if (bundleProfile343 != null && bundleEligible366) {
                        androidx.compose.material3.HorizontalDivider(
                            modifier = Modifier.padding(horizontal = 16.dp),
                            color = scheme.outlineVariant.copy(alpha = .65f))
                    }
                    if (bundleProfile343?.bundleKtalkRoom != null) {
                        org.olcbox.app.vpn.BundleChoices343(bundleProfile343, enabled && !importing, grouped = true)
                    } else if (bundleEligible366) {''',a)
tail='                    Spacer(Modifier.height(24.dp))\n'
assert section.endswith(tail)
section=section[:-len(tail)]+'                    }\n                    Spacer(Modifier.height(20.dp))\n'
a.write_text(s[:start]+section+s[end:])

a=root/"vpn/ReserveSettings338.kt"
s=a.read_text()
start=s.index("internal fun BundleChoices343(")
end=s.index("/** Root mode subtitle",start)
section=s[start:end]
section=replace(section,"internal fun BundleChoices343(base: LocationConfig, enabled: Boolean) {","internal fun BundleChoices343(base: LocationConfig, enabled: Boolean, grouped: Boolean = false) {",a)
section=replace(section,'''    Surface(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(20.dp), color = scheme.surfaceContainerLow) {
        Column(Modifier.fillMaxWidth().selectableGroup()) {''','''    val radioContent: @Composable () -> Unit = {
        Column(Modifier.fillMaxWidth().selectableGroup()) {''',a)
section=replace(section,'''        }
    }
}

''','''        }
    }
    if (grouped) {
        radioContent()
    } else {
        Surface(modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(20.dp), color = scheme.surfaceContainerLow) {
            radioContent()
        }
    }
}

''',a)
a.write_text(s[:start]+section+s[end:])

a=root/"ui/activities/AwgSettingsCardLab.kt"
s=a.read_text()
s=replace(s,''' Column(verticalArrangement=Arrangement.spacedBy(12.dp)){
  Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(scheme.surfaceContainerLow)){
''',''' Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(scheme.surfaceContainerLow)){
''',a)
s=replace(s,'''  }
  Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(scheme.surfaceContainerLow).padding(horizontal=14.dp,vertical=10.dp),
      verticalArrangement=Arrangement.spacedBy(6.dp)){
   AwgUpdateSectionRc()
  }
 }
}''','''  HorizontalDivider(modifier=Modifier.padding(horizontal=16.dp),color=scheme.outlineVariant.copy(alpha=.65f))
  Column(Modifier.fillMaxWidth().padding(horizontal=14.dp,vertical=10.dp),
      verticalArrangement=Arrangement.spacedBy(6.dp)){
   AwgUpdateSectionRc()
  }
 }
}''',a)
a.write_text(s)
# Strict source gates: two backgrounds, no new route/polling actions, no overrides.
main=(root/"ui/activities/AndroidMainScreen.kt").read_text()
i=main.index('title = "Подключения",',main.index("private fun ObhodusSettingsServers("))
j=main.index('AwgSettingsCardLab()',i)
assert main[i:j].count(".background(scheme.surfaceContainerLow)")==1
assert "grouped = true" in main[i:j]
assert s.count(".background(scheme.surfaceContainerLow)")==1
assert s.count("AwgUpdateSectionRc()")==1
print("AWG_RC_366_TWO_GROUPED_CONNECTION_CARDS")

