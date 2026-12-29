#!/usr/bin/env python3
"""Presentation-only updater overlay after full .11 UI and token overlays."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
section=root/'AwgUpdateSectionRc.kt';card=root/'AwgSettingsCardLab.kt'
s0=section.read_text();c0=card.read_text();s=s0;c=c0

def one(text,old,new):
 assert text.count(old)==1,(old[:90],text.count(old));return text.replace(old,new,1)

old=''' TextButton(onClick={
  if(sourceReady!=true){setup()}
  else{busy=true;scope.launch{performCheck()}}
 },enabled=!busy&&sourceReady!=null,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),
 colors=ButtonDefaults.textButtonColors(contentColor=scheme.onSurface)){
  Text(if(busy)"Проверяем…"else"Проверить обновления")
 }'''
new=''' OutlinedButton(onClick={
  if(sourceReady!=true){setup()}
  else{busy=true;scope.launch{performCheck()}}
 },enabled=!busy&&sourceReady!=null,
 modifier=Modifier.fillMaxWidth().heightIn(min=52.dp),shape=RoundedCornerShape(16.dp),
 colors=ButtonDefaults.outlinedButtonColors(contentColor=scheme.onSurface),
 contentPadding=PaddingValues(horizontal=16.dp,vertical=12.dp)){
  Text(if(busy)"Проверяем…"else"Проверить обновления",style=MaterialTheme.typography.labelLarge)
 }'''
s=one(s,old,new)
s=one(s,''' if(status.isNotEmpty())Text(status,style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)''',''' if(status.isNotEmpty())Text(status,modifier=Modifier.fillMaxWidth().padding(horizontal=2.dp),
  style=MaterialTheme.typography.bodyMedium,color=scheme.onSurfaceVariant)''')
# Accept exact two historical layouts: .11 has the updater separated from the
# Wi-Fi key, older grouped layout has it inside. Preserve key import/messages.
separate='''  Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(scheme.surfaceContainerLow).padding(horizontal=14.dp,vertical=10.dp),
      verticalArrangement=Arrangement.spacedBy(6.dp)){
   AwgUpdateSectionRc()
  }'''
new_section='''  Column(Modifier.fillMaxWidth().padding(horizontal=4.dp,vertical=8.dp),
      verticalArrangement=Arrangement.spacedBy(10.dp)){
   Text("Обновления приложения",style=MaterialTheme.typography.titleMedium.copy(fontWeight=FontWeight.SemiBold),
       color=scheme.onSurface)
   AwgUpdateSectionRc()
  }'''
if c.count(separate)==1:
 c=one(c,separate,new_section)
else:
 start=''' Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(scheme.surfaceContainerLow)){
'''
 c=one(c,start,''' Column(verticalArrangement=Arrangement.spacedBy(12.dp)){
  Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(scheme.surfaceContainerLow)){
''')
 grouped='''  Column(Modifier.fillMaxWidth().padding(horizontal=14.dp,vertical=10.dp),
      verticalArrangement=Arrangement.spacedBy(6.dp)){
   AwgUpdateSectionRc()
  }
 }
}'''
 c=one(c,grouped,'  }\n'+new_section+'\n }\n}')
# Restrict change to presentation. No token, verification, progress or install path changed.
for fragment in ['client.privateSourceConfigured()', 'client.savePrivateReadToken(value)', 'performCheck()', 'client.verifyForInstall(apk)', 'client.downloadPrivateRelease(candidate){progress=it}', 'client.checkPrivateRelease()', 'client.installIntent(apk)', 'LinearProgressIndicator', 'Установлена актуальная версия', 'Не удалось проверить обновления', 'Версия ${apk.catalog.versionName} готова к установке']:
 assert s.count(fragment)==s0.count(fragment) and s.count(fragment)>0,fragment
assert c.count('AwgUpdateSectionRc()')==1 and c.count('Обновления приложения')==1
assert c.count('AwgLabBackendAccess.backend')==c0.count('AwgLabBackendAccess.backend')
assert c.count('import.launch(')==c0.count('import.launch(')
assert s.replace(new,old).replace(''' if(status.isNotEmpty())Text(status,modifier=Modifier.fillMaxWidth().padding(horizontal=2.dp),
  style=MaterialTheme.typography.bodyMedium,color=scheme.onSurfaceVariant)''',''' if(status.isNotEmpty())Text(status,style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)''')==s0
section.write_text(s);card.write_text(c)
print('UPDATER_372_OUTLINED_WITH_SEPARATE_APP_SECTION_TOKEN_AND_LOGIC_UNCHANGED')
