#!/usr/bin/env python3
"""Replace the previous metadata-only button with a signed, complete APK updater."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities"
p=root/"AwgSettingsCardLab.kt"
s=p.read_text()
old='private const val AWG_PIN="v3.1.20260814"'
assert s.count(old)==1
s=s.replace(old,'private const val AWG_PIN=org.olcbox.app.awgupdate.AwgEnginePinRc.TAG',1)
start=s.index("/** An ordinary manual version check")
end=s.index("@Composable",start)
s=s[:start]+s[end:]
old='''  FilledTonalButton(onClick={
   busy=true;scope.launch{
    message=withContext(Dispatchers.IO){runCatching{checkOfficialAwgReleaseLab()}.getOrDefault("Не удалось проверить обновление")}
    busy=false
   }
  }, enabled=!busy,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(16.dp),
   colors=ButtonDefaults.filledTonalButtonColors(containerColor=scheme.surfaceContainerHighest,contentColor=scheme.onSurface)){
   Text("Проверить обновление Amnezia")
  }'''
assert s.count(old)==1
s=s.replace(old,'  AwgUpdateSectionRc()',1)
s=s.replace("import java.net.HttpURLConnection\n","").replace("import java.net.URL\n","")
p.write_text(s)
print("AWG_RC_REAL_SIGNED_UPDATE_UI_APPLIED")
