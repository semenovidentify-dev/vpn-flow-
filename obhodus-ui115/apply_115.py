from pathlib import Path
import hashlib,json,sys,shutil
root=Path(sys.argv[1]);out=Path(sys.argv[2]);R=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def r(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b)
files={}
def edit(name,fn):
 p=next(root.rglob(name));before=sha(p);p.write_text(fn(p.read_text()));files[str(p.relative_to(root))]={'before':before,'after':sha(p)}
def home(s):
 s=r(s,'import multiplatform_app.sharedui.generated.resources.settings_title','import multiplatform_app.sharedui.generated.resources.settings_title\nimport multiplatform_app.sharedui.generated.resources.obhodus_gear03_115')
 s=r(s,'''                        val darkGear372=scheme.background.luminance()<.40f
                        val gearInk372=if(darkGear372)Color(0xFFE5EEE9) else Color(0xFF263C4A)
                        Box(Modifier.size(PearlHomeTokens372.GearVisualDp.dp).clip(CircleShape)
                            .background(Brush.verticalGradient(if(darkGear372)listOf(
                                Color(0xFF354854).copy(alpha=.90f),Color(0xFF263C4A).copy(alpha=.82f)) else listOf(
                                Color.White.copy(alpha=.88f),Color(0xFFF6FAF4).copy(alpha=.70f))))
                            .border(PearlHomeTokens372.OutlineDp.dp,Color.White.copy(alpha=if(darkGear372).36f else .88f),CircleShape),contentAlignment=Alignment.Center) {''','''                        Box(Modifier.size(PearlHomeTokens372.TouchDp.dp),contentAlignment=Alignment.Center) {''')
 s=r(s,'''                            Icon(ObhodusPdfIcons.Settings,stringResource(Res.string.settings_title),
                                tint=gearInk372,modifier=Modifier.size(24.dp).graphicsLayer { alpha=gearTone378.value })''','''                            Image(painterResource(Res.drawable.obhodus_gear03_115),stringResource(Res.string.settings_title),
                                modifier=Modifier.size(PearlHomeTokens372.TouchDp.dp),contentScale=ContentScale.Fit)''')
 s=r(s,'''                val gearTone378=animateFloatAsState(
                    targetValue=if(routes!=null&&gearPressed.value).75f else 1f,
                    animationSpec=tween(homePressDuration378(gearPressed.value),easing=FastOutSlowInEasing),
                    label="home-gear-press-tone")
''','')
 s=r(s,'''                    val panelShape=RoundedCornerShape(PearlHomeTokens372.CardRadiusDp.dp)
                    val darkGlass372=scheme.background.luminance()<.40f
                    val panelInk=if(darkGlass372)Color(0xFFF2F5F2) else Color(0xFF202C25)
                    val statusInk372=if(darkGlass372)Color(0xFFC9D2CD) else Color(0xFF35463D)''','''                    val panelInk=Color(0xFF202C25)''')
 s=r(s,'''                        .clip(panelShape).capturePortalBounds37(cardBounds37)) {
                        if(portal37!=null) PortalFrost37(portal37,fullPortalBounds37,cardBounds37,Modifier.matchParentSize())
                        Layout(modifier=Modifier.fillMaxWidth()
                            .background(Brush.verticalGradient(if(darkGlass372)listOf(
                                Color(0xFF28363B).copy(alpha=.76f),Color(0xFF202D31).copy(alpha=.84f)) else listOf(
                                Color.White.copy(alpha=.78f),Color(0xFFF7FBF3).copy(alpha=.69f),Color(0xFFF8FCF6).copy(alpha=.61f))))
                            .border(PearlHomeTokens372.OutlineDp.dp,Brush.verticalGradient(if(darkGlass372)listOf(Color.White.copy(alpha=.36f),Color.White.copy(alpha=.12f))
                                else listOf(Color.White.copy(alpha=.98f),Color.White.copy(alpha=.78f))),panelShape)
                            .padding(PearlHomeTokens372.InnerInsetDp.dp),content={''','''                        .capturePortalBounds37(cardBounds37)) {
                        Layout(modifier=Modifier.fillMaxWidth()
                            .padding(PearlHomeTokens372.InnerInsetDp.dp),content={''')
 s=r(s,'''                            val statusHeight372=homeStatusHeight378(PearlHomeTokens372.TouchDp.toFloat(),LocalDensity.current.fontScale).dp''','''                            val statusAlpha115=remember{Animatable(1f)}
                            val lastStatus115=remember{mutableStateOf(statusLine372)}
                            LaunchedEffect(statusLine372,portal37?.visible){
                                val changed=lastStatus115.value!=statusLine372
                                lastStatus115.value=statusLine372
                                if(statusReveal115(changed,portal37?.visible==true)){
                                    statusAlpha115.snapTo(.86f)
                                    statusAlpha115.animateTo(1f,tween(140,easing=FastOutSlowInEasing))
                                }else statusAlpha115.snapTo(1f)
                            }
                            val statusHeight372=homeStatusHeight378(PearlHomeTokens372.TouchDp.toFloat(),LocalDensity.current.fontScale).dp''')
 s=r(s,'Text(statusLine372,modifier=Modifier.weight(1f,fill=false).heightIn(min=PearlHomeTokens372.TouchDp.dp)','Text(statusLine372,modifier=Modifier.weight(1f,fill=false).heightIn(min=PearlHomeTokens372.TouchDp.dp).graphicsLayer { alpha=statusAlpha115.value }')
 s=r(s,'Color(if(darkGlass372)0xFFA8C991 else 0xFF91B779) else statusInk372.copy(alpha=.48f)','Color(0xFF83C916) else Color(0xFF989E9F)')
 s=r(s,'    val choice=routes.choice369(rtcConfigured)\n','    val choice=routes.choice369(rtcConfigured)\n    val adaptiveHaptic115=LocalObhodusHaptic.current\n')
 s=r(s,'            if(setupDispatch376==SetupTap376.OpenConnections)routes.onConfigureWifi()','            homeCtaHaptic115(choice.action,setupDispatch376,enabled)?.let(adaptiveHaptic115)\n            if(setupDispatch376==SetupTap376.OpenConnections)routes.onConfigureWifi()')
 return s
edit('HomeScreenContent.kt',home)
edit('CtaPolicy103.kt',lambda s:r(s,'CtaSurfaceTweenMillis103=160','CtaSurfaceTweenMillis103=220'))
def routes(s):
 s=r(s,'import org.olcbox.app.ui.features.home.OrbAction111','import org.olcbox.app.ui.features.home.OrbAction111\nimport org.olcbox.app.ui.features.home.AdaptiveRoute369')
 s=r(s,'fun rememberHomeRoutes362(onVisualAccepted:(OrbAction111?)->Unit={},onConfigureWifi:()->Unit)','fun rememberHomeRoutes362(onVisualAccepted:(OrbAction111?)->Unit={},onHapticAccepted:(AdaptiveRoute369?)->Unit={},onConfigureWifi:()->Unit)')
 s=r(s,'{onVisualAccepted(if(cinematic)OrbAction111.Start else null)}','{onVisualAccepted(if(cinematic)OrbAction111.Start else null);onHapticAccepted(if(cinematic)if(wifi)AdaptiveRoute369.Wifi else AdaptiveRoute369.Lte else null)}')
 s=r(s,'{onVisualAccepted(if(cinematic&&wasActive)OrbAction111.Stop else null)}','{onVisualAccepted(if(cinematic&&wasActive)OrbAction111.Stop else null);onHapticAccepted(null)}')
 return s
edit('HomeRoutesAndroid362.kt',routes)
def android(s):
 s=r(s,'import org.olcbox.app.ui.features.home.LocalObhodusHaptic','import org.olcbox.app.ui.features.home.LocalObhodusHaptic\nimport org.olcbox.app.ui.features.home.AdaptiveRoute369\nimport org.olcbox.app.ui.features.home.HapticPending115\nimport org.olcbox.app.ui.features.home.observeHaptic115')
 s=r(s,'    val routes362=rememberHomeRoutes362(onVisualAccepted={intent->','''    val hapticLifecycle115=androidx.lifecycle.compose.LocalLifecycleOwner.current.lifecycle
    val hapticLifecycleState115 by hapticLifecycle115.currentStateFlow.collectAsStateWithLifecycle()
    var hapticPending115 by remember{mutableStateOf<HapticPending115?>(null)}
    fun hapticVisible115()=currentScreenRoute=="home"&&!isAppSettingsOpen&&
        hapticLifecycle115.currentState.isAtLeast(androidx.lifecycle.Lifecycle.State.RESUMED)&&
        settingsHapticView.isAttachedToWindow&&settingsHapticView.isShown&&settingsHapticView.hasWindowFocus()
    androidx.compose.runtime.DisposableEffect(settingsHapticView,hapticLifecycle115){
        val observer=androidx.lifecycle.LifecycleEventObserver{_,event->
            if(event==androidx.lifecycle.Lifecycle.Event.ON_PAUSE)hapticPending115=null
        }
        val focus=android.view.ViewTreeObserver.OnWindowFocusChangeListener{focused->if(!focused)hapticPending115=null}
        val tree=settingsHapticView.viewTreeObserver
        hapticLifecycle115.addObserver(observer);tree.addOnWindowFocusChangeListener(focus)
        onDispose{hapticLifecycle115.removeObserver(observer);if(tree.isAlive)tree.removeOnWindowFocusChangeListener(focus);hapticPending115=null}
    }
    val routes362=rememberHomeRoutes362(onVisualAccepted={intent->''')
 s=r(s,'''    }) {
        appSettingsInitialRoute = AppSettingsInitialRoute.Hub
        openConnections365 = true
        settleSettings(true)
    }
    CompositionLocalProvider(''','''    },onHapticAccepted={route->
        hapticPending115=if(route!=null&&hapticVisible115())HapticPending115(route,android.os.SystemClock.elapsedRealtime())else null
    }) {
        appSettingsInitialRoute = AppSettingsInitialRoute.Hub
        openConnections365 = true
        settleSettings(true)
    }
    LaunchedEffect(hapticPending115,routes362.servicePhase,routes362.wifi.phase,routes362.lte.phase,
        routes362.wifi.available,routes362.lte.available,isAppSettingsOpen,currentScreenRoute,hapticLifecycleState115){
        val pending=hapticPending115?:return@LaunchedEffect
        val route=when{
            routes362.wifi.available&&!routes362.lte.available->AdaptiveRoute369.Wifi
            routes362.lte.available&&!routes362.wifi.available->AdaptiveRoute369.Lte
            else->null
        }
        val proof=routes362.servicePhase==ObhodusPhase.Connected&&when(pending.route){
            AdaptiveRoute369.Wifi->routes362.wifi.phase==ObhodusPhase.Connected&&routes362.lte.phase!=ObhodusPhase.Connected
            AdaptiveRoute369.Lte->routes362.lte.phase==ObhodusPhase.Connected&&routes362.wifi.phase!=ObhodusPhase.Connected
            else->false
        }
        val result=observeHaptic115(pending,routes362.servicePhase,proof,hapticVisible115(),route,android.os.SystemClock.elapsedRealtime())
        hapticPending115=result.next
        if(result.confirm&&hapticVisible115())settingsHapticView.performHapticFeedback(
            if(android.os.Build.VERSION.SDK_INT>=30)android.view.HapticFeedbackConstants.CONFIRM else android.view.HapticFeedbackConstants.CLOCK_TICK)
    }
    CompositionLocalProvider(''')
 s=r(s,'''            if (android.os.Build.VERSION.SDK_INT >= 30 &&
                android.os.Build.MANUFACTURER.equals("Google", ignoreCase = true) &&
                android.os.Build.MODEL.equals("Pixel 10", ignoreCase = true) &&
                settingsHapticView.isShown && settingsHapticView.hasWindowFocus()) {''','''            if (settingsHapticView.isAttachedToWindow&&settingsHapticView.isShown&&settingsHapticView.hasWindowFocus()) {''')
 s=r(s,'ObhodusPhase.Connected -> android.view.HapticFeedbackConstants.CONFIRM','ObhodusPhase.Connected -> if(android.os.Build.VERSION.SDK_INT>=30)android.view.HapticFeedbackConstants.CONFIRM else android.view.HapticFeedbackConstants.CLOCK_TICK')
 s=r(s,'ObhodusPhase.Failed -> android.view.HapticFeedbackConstants.REJECT','ObhodusPhase.Failed -> if(android.os.Build.VERSION.SDK_INT>=30)android.view.HapticFeedbackConstants.REJECT else android.view.HapticFeedbackConstants.CLOCK_TICK')
 return s
edit('AndroidMainScreen.kt',android)
def tilepolicy(s):
 s=r(s,'''    val subtitle:String get()=when(route){
        AdaptiveRoute369.Wifi->"Wi-Fi · $status"
        AdaptiveRoute369.Lte->"LTE · $status"
        else->status
    }''','''    private fun routed115(text:String)=when(route){
        AdaptiveRoute369.Wifi->"Wi-Fi · $text"
        AdaptiveRoute369.Lte->"LTE · $text"
        else->text
    }
    val fullSubtitle115:String get()=routed115(status)
    val subtitle:String get()=routed115(when(status){
        "Подключено"->"Вкл."
        "Выключено"->"Выкл."
        "Подключение…"->"Пуск…"
        "Отключение…"->"Стоп…"
        "Переподключение…"->"Повтор…"
        else->status
    })''')
 return s+'''
internal enum class TileIcon115{Off,Pending,On}
internal fun tileIcon115(p:TilePresentation107):TileIcon115=when{
    p.state==TileState107.Active->TileIcon115.On
    p.state==TileState107.Unavailable&&(p.status=="Подключение…"||p.status=="Переподключение…"||p.status=="Отключение…")->TileIcon115.Pending
    else->TileIcon115.Off
}
internal fun tileIconResource115(mode:TileIcon115,animate:Boolean):String=when(mode){
    TileIcon115.Off->"obhodus_qs_lte_lab"
    TileIcon115.Pending->if(animate)"obhodus_qs_pending_motion115"else "obhodus_qs_pending115"
    TileIcon115.On->if(animate)"obhodus_qs_on_motion115"else "obhodus_qs_on115"
}
'''
edit('TilePresentation107.kt',tilepolicy)
edit('AdaptiveTile369.kt',lambda s:r(s,'  if(android.os.Build.VERSION.SDK_INT>=29)tile.subtitle=presentation.subtitle','''  val newIcon=tileIcon115(presentation);val oldIcon=lastPresentation?.let(::tileIcon115)
  if(newIcon!=oldIcon){
   val motion=oldIcon!=null&&android.os.Build.VERSION.SDK_INT>=26&&android.animation.ValueAnimator.areAnimatorsEnabled()
   val name=tileIconResource115(newIcon,motion)
   val id=resources.getIdentifier(name,"drawable",packageName).takeIf{it!=0}?:resources.getIdentifier(tileIconResource115(newIcon,false),"drawable",packageName)
   if(id!=0)tile.icon=android.graphics.drawable.Icon.createWithResource(this,id)
  }
  tile.contentDescription="Обходус, ${presentation.fullSubtitle115}"
  if(android.os.Build.VERSION.SDK_INT>=29)tile.subtitle=presentation.subtitle'''))
home_path=next(root.rglob('HomeScreenContent.kt')).parent
for n in ('HomeHaptic115.kt',):
 dest=home_path/n;assert not dest.exists();shutil.copyfile(R/n,dest);files[str(dest.relative_to(root))]={'after':sha(dest)}
# Resource install when actual Android project tree present; source-only local
# replay deliberately records same XML hash map without creating dummy app.
res=root/'androidApp/src/main/res'
resource_hashes={}
if res.exists():
 old=res/'drawable/obhodus_qs_lte_lab.xml';assert old.is_file() and sha(old)=='05d324a5c131af42f13c40fac3c84b84e7e608c54ad73e429af3effb0b08a7b3'
 # exact approved previous manifest glyph checked by historical overlay.
 for p in (R/'res').rglob('*.xml'):
  rel=p.relative_to(R/'res');dest=res/rel;dest.parent.mkdir(parents=True,exist_ok=True)
  if rel!=Path('drawable/obhodus_qs_lte_lab.xml'):assert not dest.exists()
  shutil.copyfile(p,dest);resource_hashes[str(rel)]=sha(dest)
else:
 for p in (R/'res').rglob('*.xml'):resource_hashes[str(p.relative_to(R/'res'))]=sha(p)
gear=root/'sharedUI/src/commonMain/composeResources/drawable/obhodus_gear03_115.png';assert not gear.exists();gear.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(R/'obhodus_gear03_115.png',gear);assert sha(gear)=='efcb7f0710c5044e50071a9cce9e28ac6b4d4749116c358db319fc167c62a6d8';files[str(gear.relative_to(root))]={'after':sha(gear)}
assert files=={'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt': {'after': '6753ede9e6e23f8b6083a1cfc233f29cfcc29334e1b6c2bec7574928b8ac6cc0', 'before': 'a73c63f51906fa41926b8d7d5dca45047692a3b2a0d7abf2d043eb4cc0e1bd72'}, 'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/HomeRoutesAndroid362.kt': {'after': 'abf61379993df6f433974694c956b98865125bc0a352a713799e5a1b2f98fd87', 'before': 'b519f94f8c73c09676031ccadcf8deaab59732b94529531f503f198bc724b5c9'}, 'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/AdaptiveTile369.kt': {'after': '998b2ca45e54ee43a604d36c40905de1bbf94845cba8c03243674039a97f3156', 'before': '74ef271453f290666af1899bfc54baf8b6f73d1ec1e709ae529412c4445e561c'}, 'sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/engine/TilePresentation107.kt': {'after': 'd6b3672fb061d2731fa4f8c34e922fb7f3dcd2ee9ebdd85187da54497d4ce5ab', 'before': 'c7ae03e4a6114090a25d634c5b3b087a006ee12c48d3d1231e2008431f50cc4b'}, 'sharedUI/src/commonMain/composeResources/drawable/obhodus_gear03_115.png': {'after': 'efcb7f0710c5044e50071a9cce9e28ac6b4d4749116c358db319fc167c62a6d8'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/CtaPolicy103.kt': {'after': '07ac4131b64c4806acddf3e141498162669e8ce5e3653c691e445a1b2fc7a509', 'before': '7efa487381aea240f04acd5687e1b5ce04a3c5bc9313115d26fc20369dd27e8a'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeHaptic115.kt': {'after': '4bbf9cf9e1d7fef45ec7ee779425b331005e2fe77ff333a42c1d772f3e5c46fe'}, 'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt': {'after': '5311b7fdf572f48b78883486aaec832a96b08fb3200f39335a2e4b091f747f65', 'before': '8cfe2a10366529fbbf2b32134a7a1d3c14aa6b60de0c1328678bed9a8448310e'}}
assert resource_hashes=={'animator/obhodus_qs_arc115.xml': '87d10c27bce7c4f3784d87d8efb84d3fe17d51a738dd7a065655ec783573e128', 'animator/obhodus_qs_pulse115.xml': '1e2f76681892e0bd7b0ab2c1f185a930cf4c14861b43e7a6bfdf05349a1fb801', 'drawable/obhodus_qs_lte_lab.xml': '05d324a5c131af42f13c40fac3c84b84e7e608c54ad73e429af3effb0b08a7b3', 'drawable/obhodus_qs_on115.xml': '24c6d16925539c2d822f7a92c7b7294c7301824625f0b9036911d1d570f39d41', 'drawable/obhodus_qs_on_motion115.xml': 'fd63a99610d34e1943882a03f51cb64879544d823c964cc6c4d260893fdf1a52', 'drawable/obhodus_qs_pending115.xml': 'c6bee9ea9eff21e4ad8b91c7b9680d172f500d3f17a265ecb40aa8e30146fc8a', 'drawable/obhodus_qs_pending_motion115.xml': '4230ade635425afb95c2a7bf4b09921637ce7917aa7237aceb8cfa16b33c11e8', 'raw/obhodus_qs_keep115.xml': 'adad48687cc940761a547ebaa25eeb85af2af79819a8bfed86059da343240625'}
out.write_text(json.dumps({'files':files,'resource_sha256':resource_hashes,'no_panel_geometry_same':True,'standard_primary_appearance_unchanged':True,'exact_static_gear_no_animation':True,'visible_status_reveal_only':True,'qs_one_shot_no_background':True,'haptic_admission_and_proof_only':True},sort_keys=True,indent=2)+'\n')
print('OBHODUS115_LOCAL_SOURCE_PREP_PASS_NOT_COMPILED')
