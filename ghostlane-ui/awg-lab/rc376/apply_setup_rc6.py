#!/usr/bin/env python3
"""Narrow presentation-only RC6 overlay with cached identical RC5 motion."""
from pathlib import Path
import sys,shutil,hashlib,json
root=Path(sys.argv[1]);here=Path(__file__).resolve().parent
a=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities'
c=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/home'
l=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/features/locations/LocationViewModel.kt'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def swap(s,old,new,n=1):
 assert s.count(old)==n,(old[:90],s.count(old))
 return s.replace(old,new)
p=a/'AndroidMainScreen.kt';home=c/'HomeScreenContent.kt'
before={str(x.relative_to(root)):sha(x) for x in (p,home,l)}
s=l.read_text()
s=swap(s,'''    var locations = mutableStateListOf<LocationItem>()
        private set''','''    var locations = mutableStateListOf<LocationItem>()
        private set

    // Null until the current persisted inventory has been read successfully.
    // Refused/migrated selections are not a clean-install empty inventory.
    var emptyLocationInventory376 by mutableStateOf<Boolean?>(null)
        private set''')
s=swap(s,'''            selectedLocationId = nextSelectedId
            onComplete()''','''            selectedLocationId = nextSelectedId
            emptyLocationInventory376 = org.olcbox.app.ui.features.home.emptyLocationInventory376(
                nextLocations.isNotEmpty(),bundle.refusedLists.isNotEmpty(),bundle.selectionWithdrawn,
                !currentSelectedId.isNullOrBlank())
            onComplete()''')
l.write_text(s)
s=p.read_text()
s=swap(s,'''    val settingsFraction = remember { mutableFloatStateOf(1f) }
    var settingsMotionJob''','''    val settingsFraction = remember { mutableFloatStateOf(1f) }
    // One cached normalized RC5 appearance per actual snapshot change.
    // All four draw/layer readers consume this value; no frame composition.
    val settingsAppearance376=remember(settingsDensity374,settingsReducedMotion372) {
        androidx.compose.runtime.derivedStateOf {
            org.olcbox.app.ui.features.home.settingsBackdrop375(settingsFraction.floatValue,settingsMoving,
                1f,settingsDensity374,android.os.Build.VERSION.SDK_INT>=31,settingsReducedMotion372)
        }
    }
    val settingsHomeAppearance376=remember(settingsAppearance376) { { settingsAppearance376.value } }
    var settingsMotionJob''')
s=swap(s,'''        org.olcbox.app.ui.features.home.LocalSettingsHomeAppearance374 provides {
            org.olcbox.app.ui.features.home.settingsBackdrop375(settingsFraction.floatValue,settingsMoving,
                0f,settingsDensity374,android.os.Build.VERSION.SDK_INT>=31,settingsReducedMotion372)
        },''','''        org.olcbox.app.ui.features.home.LocalSettingsHomeAppearance374 provides settingsHomeAppearance376,
        org.olcbox.app.ui.features.home.LocalEmptyLocationInventory376 provides
            (if(locationViewModel.locations.isNotEmpty() || locationViewModel.refusedLists.isNotEmpty() ||
                locationViewModel.selectedLocationId!=null) false else locationViewModel.emptyLocationInventory376),''')
s=swap(s,'''        val settingsWash374=settingsSheetWash374(MaterialTheme.colorScheme.background.luminance()<.5f)''','''        val settingsDark376=MaterialTheme.colorScheme.background.luminance()<.5f
        val settingsWash374=remember(settingsDark376){ settingsSheetWash374(settingsDark376) }''')
s=swap(s,'''            val hidden=settingsFraction.floatValue.coerceIn(0f,1f)
            val motion=org.olcbox.app.ui.features.home.settingsBackdrop375(hidden,settingsMoving,size.width,1.dp.toPx(),android.os.Build.VERSION.SDK_INT>=31,settingsReducedMotion372)''','''            val motion=settingsAppearance376.value''',2)
s=swap(s,'            translationX=motion.contentTranslationPx','            translationX=size.width*motion.contentTranslationPx')
p.write_text(s)
s=home.read_text()
s=swap(s,'''internal val LocalSettingsHomeAppearance374=compositionLocalOf<()->SettingsBackdrop374>{
    { settingsBackdrop375(1f,false,0f,1f,false,false) }
}''','''internal val LocalSettingsHomeAppearance374=compositionLocalOf<()->SettingsBackdrop374>{
    { settingsBackdrop375(1f,false,0f,1f,false,false) }
}
internal val LocalEmptyLocationInventory376=compositionLocalOf<Boolean?>{null}''')
s=swap(s,'''    val adaptive369=routes?.choice369(rtcReady369)
    val blocked=''', '''    val adaptive369=routes?.choice369(rtcReady369)
    val emptyInventory376=LocalEmptyLocationInventory376.current
    val setupMode376=if(routes!=null&&adaptive369!=null)
        setupPresentation376(adaptive369,routes.wifiProfile,emptyInventory376,rtcReady369)
        else SetupPresentation376.Existing
    val blocked=''')
s=swap(s,'''                                failed->"Ошибка"+(routeName372?.let{" · $it"}?:"")
                                adaptive369?.action==AdaptiveAction369.NoNetwork''','''                                failed->"Ошибка"+(routeName372?.let{" · $it"}?:"")
                                !blocked&&setupMode376==SetupPresentation376.ConfigureVpn->"Добавьте профиль VPN"
                                !blocked&&setupMode376==SetupPresentation376.Checking->"Проверяем настройки"
                                adaptive369?.action==AdaptiveAction369.NoNetwork''')
s=swap(s,'''onConfigureRtc=routes.onConfigureWifi,onRouteStart={},raisedGlass372=true)''','''onConfigureRtc=routes.onConfigureWifi,onRouteStart={},raisedGlass372=true,setupMode376=setupMode376)''')
s=swap(s,'''private fun HomeRoutes362(routes:HomeRoutesState362,rtcConfigured:Boolean,blocked:Boolean,onConfigureRtc:()->Unit,onRouteStart:()->Unit,raisedGlass372:Boolean=false){''','''private fun HomeRoutes362(routes:HomeRoutesState362,rtcConfigured:Boolean,blocked:Boolean,onConfigureRtc:()->Unit,onRouteStart:()->Unit,raisedGlass372:Boolean=false,
    setupMode376:SetupPresentation376=SetupPresentation376.Existing){''')
s=swap(s,'''    val label=if(routes.systemManaged)"Управляется системой"else if(blocked)"Комната заполнена"else when(choice.action){''','''    val label=if(routes.systemManaged)"Управляется системой"else if(blocked)"Комната заполнена"
        else if(setupMode376==SetupPresentation376.ConfigureVpn)"Настроить VPN"
        else if(setupMode376==SetupPresentation376.Checking)"Проверяем настройки…"
        else when(choice.action){''')
s=swap(s,'''        blocked->""
        choice.failed->"Не удалось подключиться"''','''        blocked->""
        setupMode376==SetupPresentation376.ConfigureVpn->"Добавьте профиль VPN"
        setupMode376==SetupPresentation376.Checking->""
        choice.failed->"Не удалось подключиться"''')
s=swap(s,'''    val enabled=!blocked&&choice.action!=AdaptiveAction369.Wait&&choice.action!=AdaptiveAction369.NoNetwork''','''    val setupDispatch376=setupTap376(setupMode376,blocked)
    val enabled=when(setupDispatch376){
        SetupTap376.OpenConnections->true
        SetupTap376.Ignore->false
        SetupTap376.ExistingAction->choice.action!=AdaptiveAction369.Wait&&choice.action!=AdaptiveAction369.NoNetwork
    }''')
s=swap(s,'''            when(choice.action){
                AdaptiveAction369.Stop,AdaptiveAction369.Cancel->routes.onStopOwned()''','''            // Generic clean setup reuses the established direct Connections
            // callback. It never starts VPN, requests permission, or imports a key.
            if(setupDispatch376==SetupTap376.OpenConnections)routes.onConfigureWifi()
            else if(setupDispatch376==SetupTap376.ExistingAction)when(choice.action){
                AdaptiveAction369.Stop,AdaptiveAction369.Cancel->routes.onStopOwned()''')
home.write_text(s)
added=c/'SetupPresentation376.kt';assert not added.exists();shutil.copyfile(here/added.name,added)
after={str(x.relative_to(root)):sha(x) for x in (p,home,l,added)}
receipt={'base':'12b77b871d5a96cded1d29c22686f65b55d59922','before':before,'after':after,'version':'37.0.0-rc.6','versionCode':101006}
if len(sys.argv)>2:Path(sys.argv[2]).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print('RC6_GENERIC_SETUP_AND_IDENTICAL_MOTION_CACHE_EXACT_ANCHORS_APPLIED')
