#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,shutil,sys,xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent
BASE='289daa78e81c223df1abb4febfffa9cc0f8267bc'
C=Path('sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home')
A='{http://schemas.android.com/apk/res/android}'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def swap(s,old,new):
 assert s.count(old)==1,(old[:90],s.count(old))
 return s.replace(old,new)
def validate_icon(old,new):
 a,b=ET.parse(old).getroot(),ET.parse(new).getroot()
 assert a.tag==b.tag=='vector' and a.attrib==b.attrib
 assert len(b)==1 and b[0].tag=='group'
 g=b[0]
 assert g.get(A+'pivotX')==g.get(A+'pivotY')=='12'
 assert g.get(A+'scaleX')==g.get(A+'scaleY')=='1.11'
 assert len(a)==len(g)==3
 for i in range(3):
  assert a[i].get(A+'pathData')==g[i].get(A+'pathData')
  oldattr=dict(a[i].attrib);newattr=dict(g[i].attrib)
  if i<2:
   assert newattr.pop(A+'strokeWidth')==['1.75','1.85'][i]
   assert oldattr.pop(A+'strokeWidth')==['1.65','1.75'][i]
  assert oldattr==newattr
 assert not any(v.startswith('@') for x in b.iter() for v in x.attrib.values())
 return b
def main():
 target=Path(sys.argv[1]);out=Path(sys.argv[2])
 home=target/C/'HomeScreenContent.kt'
 assert sha(home)=='3354d24efe52133b0802922291e397764f90b4aa9457b7465a9433532018efc2'
 assert sha(target/C/'FullPortal37.kt')=='662da91d087ef1377f89b4921618d4d312a644787caac27e5a4f789a6ce02b4c'
 provider=target/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/HomeRoutesAndroid362.kt'
 assert sha(provider)=='800d88d5d699b0f16643619330e02aab25c3879f1aaca87cdd59537d28126485'
 icon=target/'androidApp/src/main/res/drawable/obhodus_qs_lte_lab.xml'
 assert sha(icon)=='272d076b0df458b42a832f695a49e864857043e8fc9a1ce9f79b86196d330d6d'
 newicon=ROOT/'obhodus_qs_lte_lab.xml';validate_icon(icon,newicon)
 shutil.copyfile(newicon,icon)
 shutil.copyfile(ROOT/'CtaPolicy103.kt',target/C/'CtaPolicy103.kt')
 s=home.read_text()
 s=swap(s,'import androidx.compose.ui.draw.drawBehind','import androidx.compose.ui.draw.drawBehind\nimport androidx.compose.ui.draw.drawWithContent')
 s=swap(s,'''    val global=routes.servicePhase
    val routeName=when(choice.route){AdaptiveRoute369.Wifi->"Wi-Fi";AdaptiveRoute369.Lte->"LTE";else->""}
    val label=if(routes.systemManaged)"Управляется системой"else if(blocked)"Комната заполнена"
        else if(setupMode376==SetupPresentation376.ConfigureVpn)"Настроить VPN"''','''    val global=routes.servicePhase
    val stopping103=global==ObhodusPhase.Stopping||routes.wifi.phase==ObhodusPhase.Stopping||routes.lte.phase==ObhodusPhase.Stopping
    val routeName=when(choice.route){AdaptiveRoute369.Wifi->"Wi-Fi";AdaptiveRoute369.Lte->"LTE";else->""}
    val label=if(routes.systemManaged)"Управляется системой"else if(blocked)"Комната заполнена"
        else if(stopping103)"Отключение…"
        else if(setupMode376==SetupPresentation376.ConfigureVpn)"Настроить VPN"''')
 s=swap(s,'''    val enabled=when(setupDispatch376){
        SetupTap376.OpenConnections->true
        SetupTap376.Ignore->false
        SetupTap376.ExistingAction->choice.action!=AdaptiveAction369.Wait&&choice.action!=AdaptiveAction369.NoNetwork
    }
    val scheme=MaterialTheme.colorScheme
    val accent372=homeCtaAccent378(raisedGlass372,enabled,choice,setupMode376)
    val tint=if(accent372){if(raisedGlass372)Color(0xFF35451E)else ObhodusInk} else if(enabled)scheme.onSurface else scheme.onSurfaceVariant.copy(alpha=.68f)
    val container=if(accent372)ObhodusLime else if(enabled)scheme.surface else scheme.surfaceVariant.copy(alpha=.52f)
''','''    val eligible103=when(setupDispatch376){
        SetupTap376.OpenConnections->true
        SetupTap376.Ignore->false
        SetupTap376.ExistingAction->choice.action!=AdaptiveAction369.Wait&&choice.action!=AdaptiveAction369.NoNetwork
    }
    val presentation103=homeCtaPresentation103(raisedGlass372,eligible103,choice,setupMode376,stopping103,blocked,routes.systemManaged)
    val enabled=presentation103.enabled
    val scheme=MaterialTheme.colorScheme
    val tint=when(presentation103.tone){
        CtaTone103.Lime->if(raisedGlass372)Color(CtaInkArgb103)else ObhodusInk
        CtaTone103.LightSecondary->Color(CtaInkArgb103)
        CtaTone103.Neutral->if(enabled)scheme.onSurface else scheme.onSurfaceVariant.copy(alpha=.68f)
    }
    val targetContainer103=when(presentation103.tone){
        CtaTone103.Lime->ObhodusLime
        CtaTone103.LightSecondary->Color(CtaSecondaryArgb103)
        CtaTone103.Neutral->if(enabled)scheme.surface else scheme.surfaceVariant.copy(alpha=.52f)
    }
    // Same exact white target through Connected, accepted Stop and Stopping.
    // Only a real tone change starts a finite tween. Disabled interaction
    // never modifies this material; no content crossfade or blank frame.
    val container103=animateColorAsState(targetContainer103,
        animationSpec=tween(ctaSurfaceDuration103(raisedGlass372,presentation103.tone),easing=FastOutSlowInEasing),
        label="home-primary-material-tone")
    val border103=if(presentation103.tone==CtaTone103.Neutral)scheme.outlineVariant.copy(alpha=.52f)else container103.value
''')
 s=swap(s,'''drawRect(androidx.compose.ui.graphics.lerp(container,tint,homePressTone378(enabled,pressTone378.value)))''',
        '''drawRect(androidx.compose.ui.graphics.lerp(container103.value,tint,homePressTone378(presentation103.pressVisual,pressTone378.value)))''')
 s=swap(s,'''if(accent372)ObhodusLime else scheme.outlineVariant.copy(alpha=.52f),shape)''','''border103,shape)''')
 s=swap(s,'''        Text(label,style=MaterialTheme.typography.titleLarge.copy(fontWeight=FontWeight.Bold),color=tint,textAlign=TextAlign.Center)
        if(!raisedGlass372&&subtitle.isNotEmpty())Text(subtitle,style=MaterialTheme.typography.bodySmall,color=if(choice.active&&!blocked)ObhodusInk else scheme.onSurfaceVariant,textAlign=TextAlign.Center)''','''        val labelStyle103=MaterialTheme.typography.titleLarge.copy(fontWeight=FontWeight.Bold)
        if(raisedGlass372){
            // Reserve the largest label footprint before any stop transition,
            // including multiline accessibility font scaling. Measurement
            // only: no alpha layer, no rendering, no additional spoken labels.
            Box(Modifier.fillMaxWidth(),contentAlignment=Alignment.Center){
                val measureOnly103=Modifier.drawWithContent{}.clearAndSetSemantics{}
                Text("Разблокировать",modifier=measureOnly103,style=labelStyle103,textAlign=TextAlign.Center)
                Text("Отключение…",modifier=measureOnly103,style=labelStyle103,textAlign=TextAlign.Center)
                Text(label,style=labelStyle103,color=tint,textAlign=TextAlign.Center)
            }
        }else Text(label,style=labelStyle103,color=tint,textAlign=TextAlign.Center)
        if(!raisedGlass372&&subtitle.isNotEmpty())Text(subtitle,style=MaterialTheme.typography.bodySmall,color=if(choice.active&&!blocked)ObhodusInk else scheme.onSurfaceVariant,textAlign=TextAlign.Center)''')
 home.write_text(s)
 h=s[s.index('private fun HomeRoutes362('):]
 assert 'val enabled=presentation103.enabled' in h and '.clickable(enabled=enabled,role=Role.Button' in h
 assert '.rejectPrimaryDrags371(enabled)' in h and 'routes.onStopOwned()' in h
 assert 'CtaTone103.LightSecondary->Color(CtaSecondaryArgb103)' in h
 assert 'else if(stopping103)"Отключение…"' in h
 assert 'animateColorAsState(targetContainer103' in h and 'homePressTone378(presentation103.pressVisual,pressTone378.value)' in h
 assert 'Modifier.drawWithContent{}.clearAndSetSemantics{}' in h and 'Crossfade' not in h
 assert 'homeCtaAccent378(raisedGlass372,enabled' not in h
 receipt={'schema':1,'base':BASE,'version':'1.0.3','version_code':101012,
   'home_before_sha256':'3354d24efe52133b0802922291e397764f90b4aa9457b7465a9433532018efc2','home_after_sha256':sha(home),
   'policy_sha256':sha(target/C/'CtaPolicy103.kt'),'stop_provider_unchanged_sha256':sha(provider),
   'hd_renderer_unchanged_sha256':sha(target/C/'FullPortal37.kt'),'icon_before_sha256':'272d076b0df458b42a832f695a49e864857043e8fc9a1ce9f79b86196d330d6d',
   'icon_source_sha256':sha(icon),'icon_scale':1.11,'icon_strokes':[1.75,1.85],'icon_min_sampled_margin_dp':1.051,
   'cta_secondary_argb':'FFF8FAF9','cta_ink_argb':'FF35451E','cta_lime_argb':'FFD7FF3E','cta_surface_transition_ms':160,
   'host_state_cases':9632,'scope':'UI CTA material/label geometry, static QS vector only'}
 out.write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
 print('OBHODUS103_EXACT_HD_UI_CTA_STEADY_WHITE_AND_QS_SCALE_SOURCE_PASS')
if __name__=='__main__':main()
