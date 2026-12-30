from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1]);out=Path(sys.argv[2]);here=Path(__file__).parent
cc='sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/'
ae='sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/'
files={}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def edit(name,expected,changes):
 p=root/name;before=sha(p);assert before==expected,(name,before,expected);s=p.read_text()
 for a,b in changes:
  assert s.count(a)==1,(name,a,s.count(a));s=s.replace(a,b)
 p.write_text(s);files[name]={'before':before,'after':sha(p)}
edit(cc+'PortalArtwork371.kt','9db0ff0c43a51caa8acad3e40e5d23359a14a5138873a29024aa6ec0699be426',[("    val ripple102=RippleSession101()","    val ripple102=RippleSession101()\n    // One static 208x208 sprite, not a playback frame or lifecycle job.\n    var orbImage116: androidx.compose.ui.graphics.ImageBitmap?=null")])
edit(cc+'InteractiveOrb111.kt','b5682af1779015ac5a8b7bfe42c674ca3ef532b5aa741bffb3550f326567111d',[("    val s=remember{InteractiveOrbSession111().apply{ball=OrbPoint111(OrbRestX111,if(showOrb)OrbRestY111 else OrbSinkY111)}}","    val owner116=LocalPortalSession371.current\n    val s=remember(owner116){InteractiveOrbSession111().apply{image=owner116?.orbImage116;ball=OrbPoint111(OrbRestX111,if(showOrb)OrbRestY111 else OrbSinkY111)}}"),("        s.image=withContext(Dispatchers.Default){try{","        val decoded116=withContext(Dispatchers.Default){try{"),("        }catch(e:CancellationException){throw e}catch(e:Exception){null}}\n    }","        }catch(e:CancellationException){throw e}catch(e:Exception){null}}\n        if(decoded116!=null){s.image=decoded116;owner116?.orbImage116=decoded116}\n    }")])
edit(ae+'AdaptiveTile369.kt','998b2ca45e54ee43a604d36c40905de1bbf94845cba8c03243674039a97f3156',[(" private var lastPresentation:TilePresentation107?=null"," private var lastPresentation:TilePresentation107?=null\n private var lastHaptic116:Long?=null"),("  if(!ok)Toast.makeText","  if(ok&&listening!=null){\n   val at=SystemClock.elapsedRealtime()\n   if(runTileHaptic116(this,ok,true,at,lastHaptic116))lastHaptic116=at\n  }\n  if(!ok)Toast.makeText")])
edit(ae+'TilePresentation107.kt','d6b3672fb061d2731fa4f8c34e922fb7f3dcd2ee9ebdd85187da54497d4ce5ab',[("package org.olcbox.app.vpn.service.engine","package org.olcbox.app.vpn.service.engine")])
p=root/(ae+'TilePresentation107.kt');p.write_text(p.read_text()+"\ninternal fun tileHapticAllowed116(accepted:Boolean,listening:Boolean,interactive:Boolean,enabled:Boolean,now:Long,last:Long?):Boolean=accepted&&listening&&interactive&&enabled&&now>=0L&&(last==null||(now>=last&&now-last>=150L))\n");files[ae+'TilePresentation107.kt']['after']=sha(p)
n=ae+'TileHaptic116.kt';p=root/n;assert not p.exists();p.write_bytes((here/'TileHaptic116.kt').read_bytes());files[n]={'after':sha(p)}
edit('androidApp/src/main/AndroidManifest.xml','9d5f13a177528c8aa0c32e4a504c1e325e103745ad728e1444c9cf05d623cc8a',[("    <uses-permission android:name=\"android.permission.REQUEST_INSTALL_PACKAGES\" />","    <uses-permission android:name=\"android.permission.REQUEST_INSTALL_PACKAGES\" />\n    <uses-permission android:name=\"android.permission.VIBRATE\" />")])
orb=(root/(cc+'InteractiveOrb111.kt')).read_text();portal=(root/(cc+'PortalArtwork371.kt')).read_text();tile=(root/(ae+'AdaptiveTile369.kt')).read_text();haptic=(root/n).read_text()
assert orb.count('owner116?.orbImage116')==2 and 'if(!visible||s.image!=null)return@LaunchedEffect' in orb
assert portal.count('orbImage116')==1 and 'orbImage116' not in portal[portal.index('fun hide()'):]
assert tile.count('runTileHaptic116(')==1 and tile.index('runTileHaptic116(')>tile.index('val ok=when(now.action)') and 'if(ok&&listening!=null)' in tile
assert all(x in haptic for x in ('EFFECT_CLICK','HAPTIC_FEEDBACK_ENABLED','USAGE_TOUCH','isInteractive','hasVibrator'))
assert not any(x in haptic for x in ('while(','delay(','repeat(','USAGE_ALARM','FLAG_BYPASS','USAGE_NOTIFICATION','VibrationEffect.createWaveform'))
out.write_text(json.dumps({'files':files,'one_static_root_orb_sprite':True,'foreground_decode_only':True,'accepted_qs_touch_only':True,'honors_system_haptic_and_interactive':True,'no_new_background_jobs':True},indent=2,sort_keys=True)+'\n')
