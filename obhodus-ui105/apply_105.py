#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parent
BASE='d3b6bd2417005c60ed1fcd6281d4f5feb6586f3a'
C=Path('sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home')
A=Path('sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def patch_tone(s):
 old='internal const val CtaOutlineLimeArgb104=0xFF98B63C'
 new='internal const val CtaOutlineLimeArgb104=0xFFCED5D1'
 assert s.count(old)==1 and 'internal const val CtaOutlineNeutralArgb104=0xFFD6DDD8' in s
 t=s.replace(old,new)
 assert t.replace(new,old)==s and t.count(new)==1
 return t
def patch_titles(s):
 old='val label = if (wifi) "Wi-Fi · AmneziaWG" else "LTE · olcRTC"'
 new='val label = if (wifi) "Wi-Fi" else "LTE"'
 assert s.count(old)==1
 t=s.replace(old,new)
 assert t.replace(new,old)==s and t.count(new)==1
 assert 'configured -> "Настроено"' in t and 'val detail = if (!canEdit)' in t
 return t
def main():
 target=Path(sys.argv[1]);out=Path(sys.argv[2])
 before={C/'CtaOutline104.kt':'6ff650df586068898f3eb6aa0b512a45a75ca5d4ee2487dab05dc4898a1b3ee8',
 C/'HomeScreenContent.kt':'737b70215b81826deda0de2c4fe6fb09d4c08b1ec87765c97a5c99f19abd1f34',
 C/'CtaPolicy103.kt':'7efa487381aea240f04acd5687e1b5ce04a3c5bc9313115d26fc20369dd27e8a',
 C/'FullPortal37.kt':'662da91d087ef1377f89b4921618d4d312a644787caac27e5a4f789a6ce02b4c',
 A/'HomeRoutesAndroid362.kt':'55c2b83eae20546cff4f1d843836c0445d3873fae97319707ea836bee6aebbdf',
 A/'AwgSettingsCardLab.kt':'eda480e75497339f4e9a3fd2b29e316f36c20ed992fd91316dbb6b900d519510',
 Path('androidApp/src/main/res/drawable/obhodus_qs_lte_lab.xml'):'05d324a5c131af42f13c40fac3c84b84e7e608c54ad73e429af3effb0b08a7b3'}
 for f,h in before.items():assert sha(target/f)==h,(str(f),sha(target/f),h)
 p=target/C/'CtaOutline104.kt';s=p.read_text();p.write_text(patch_tone(s))
 card=target/A/'AwgSettingsCardLab.kt';card.write_text(patch_titles(card.read_text()))
 h=(target/C/'HomeScreenContent.kt').read_text()
 assert 'BorderTone104.MutedLimeOutline->Color(CtaOutlineLimeArgb104)' in h
 assert 'CtaTone103.LightSecondary->Color(CtaSecondaryArgb103)' in h
 assert h.count('ctaSurfaceDuration103(raisedGlass372,presentation103.tone)')==2
 assert 'if(raisedGlass372)PearlHomeTokens372.OutlineDp.dp else 1.dp,border104.value,shape' in h
 assert 'routes.stopOriginActive104,previousActive104,blocked,routes.systemManaged' in h
 assert 'AdaptiveAction369.Stop,AdaptiveAction369.Cancel->routes.onStopOwned(choice.active)' in h
 for f,hash in before.items():
  if f not in (C/'CtaOutline104.kt',A/'AwgSettingsCardLab.kt'):assert sha(target/f)==hash
 receipt={'schema':1,'base':BASE,'version':'1.0.5','version_code':101014,'before':{str(k):v for k,v in before.items()},
  'after':{str(C/'CtaOutline104.kt'):sha(p),str(A/'AwgSettingsCardLab.kt'):sha(card)},'outline_before_argb':'FF98B63C','outline_after_argb':'FFCED5D1',
  'cancel_outline_unchanged_argb':'FFD6DDD8','only_one_color_literal_changed':True,
  'surface_and_outline_duration_ms':160,'outline_width_and_shape_unchanged':True,
  'connection_card_titles_shortened':True,'scope':'Connected/Stopping outline tone and LTE/Wi-Fi card titles only'}
 out.write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
 print('OBHODUS105_EXACT_OUTLINE_TONE_AND_CONNECTION_TITLES_ONLY_SOURCE_PASS')
if __name__=='__main__':main()
