#!/usr/bin/env python3
"""Home must be correct even on a fresh install with only an AWG profile.
Reuse existing home components; separate state/stop action only while AWG active."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"sharedUI/src"
common=root/"commonMain/kotlin/org/olcbox/app/ui/features/home/HomeScreenContent.kt"
s=common.read_text()
# Only the modern/direct Android FlowHome; LegacyFlowHome remains unchanged.
start=s.index("private fun FlowHome(")
end=s.index("private fun LegacyFlowHome(",start)
front=s[:start]; body=s[start:end]; tail=s[end:]
def edit(old,new):
 global body
 if body.count(old)!=1:raise SystemExit(f"unsafe home anchor {body.count(old)}: {old[:120]}")
 body=body.replace(old,new,1)
edit("    val empty = locations.isEmpty()",'''    val awg=LocalAwgHomeControlLab.current
    val empty = locations.isEmpty()&&awg==null''')
edit("val choose = !empty && selected == null && !chrome.isActive && !chrome.isBusy","val choose = awg==null&&!empty && selected == null && !chrome.isActive && !chrome.isBusy")
edit("val busy = chrome.action.kind == PkActionKind.Busy","val busy = awg?.phase==ObhodusPhase.Connecting || (awg==null&&chrome.action.kind == PkActionKind.Busy)")
edit("val blocked = !empty && chrome.action.kind == PkActionKind.Blocked","val blocked = awg==null&&!empty && chrome.action.kind == PkActionKind.Blocked")
edit("    val label = when {","    val label = awg?.actionLabel ?: when {")
edit("    val phase = obhodusPhase(chrome.isActive, chrome.isBusy,","    val phase = awg?.phase ?: obhodusPhase(chrome.isActive, chrome.isBusy,")
edit("    val displayLabel = if (!empty && !choose && !blocked && phase == ObhodusPhase.Failed)","    val displayLabel = if (awg==null&&!empty && !choose && !blocked && phase == ObhodusPhase.Failed)")
edit("        if (empty) callbacks.onAddClick()","        if(awg!=null)awg.onStop()\n        else if (empty) callbacks.onAddClick()")
edit("                if (connected) {\n                    Spacer(Modifier.height(6.dp))","""                awg?.let { route ->
                    Spacer(Modifier.height(6.dp))
                    Text(route.subtitle,textAlign=TextAlign.Center,style=MaterialTheme.typography.bodyMedium,
                        color=MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (connected) {
                    Spacer(Modifier.height(6.dp))""")
edit("                chrome.secondaryAction?.let { secondary ->","                chrome.secondaryAction?.takeIf{awg==null}?.let { secondary ->")
s=front+body+tail
s+="\ninternal data class AwgHomeControlLab(val phase:ObhodusPhase,val subtitle:String,val actionLabel:String,val onStop:()->Unit)\ninternal val LocalAwgHomeControlLab=compositionLocalOf<AwgHomeControlLab?>{null}\n"
common.write_text(s)
android=root/"androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt"
s=android.read_text()
old="    CompositionLocalProvider(\n        LocalFlowHomeVisible provides !isAppSettingsOpen,"
assert s.count(old)==1
s=s.replace(old,'''    val awgHomeStatusLab by org.olcbox.app.vpn.service.engine.AwgControlLab.state.collectAsStateWithLifecycle()
    val awgHomeLab=when(awgHomeStatusLab){
        org.olcbox.app.vpn.service.engine.AwgControlLab.State.Off,
        org.olcbox.app.vpn.service.engine.AwgControlLab.State.Unavailable->null
        else->org.olcbox.app.ui.features.home.AwgHomeControlLab(
            phase=when(awgHomeStatusLab){
                org.olcbox.app.vpn.service.engine.AwgControlLab.State.Active->ObhodusPhase.Connected
                org.olcbox.app.vpn.service.engine.AwgControlLab.State.Starting->ObhodusPhase.Connecting
                else->ObhodusPhase.Failed
            },
            subtitle="AmneziaWG • Wi-Fi",
            actionLabel=if(awgHomeStatusLab==org.olcbox.app.vpn.service.engine.AwgControlLab.State.Starting)"Отмена" else "Отключить",
            onStop={
                runCatching {context.startService(android.content.Intent().apply{
                    setClassName(context.packageName,org.olcbox.app.vpn.service.OlcboxVpnActions.SERVICE_CLASS_NAME)
                    action=org.olcbox.app.vpn.service.OlcboxVpnActions.ACTION_STOP_VPN
                })}
            }
        )
    }
    CompositionLocalProvider(
        org.olcbox.app.ui.features.home.LocalAwgHomeControlLab provides awgHomeLab,
        LocalFlowHomeVisible provides !isAppSettingsOpen,''',1)
android.write_text(s)
service=root/"androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt"
s=service.read_text()
old="        if(!youtubeRequested || (!SmartConnectionControl334.enabled.value && !youtubeOnlyRequested) ||"
assert s.count(old)==1
s=s.replace(old,"        if(awgRequestedLab || !youtubeRequested || (!SmartConnectionControl334.enabled.value && !youtubeOnlyRequested) ||",1)
old="            val provider=when(OlcboxVpnState.activeLocation?.bypassProvider) {"
assert s.count(old)==1
s=s.replace(old,'            val provider=if(awgOwnerLab)"amneziawg" else when(OlcboxVpnState.activeLocation?.bypassProvider) {',1)
old="            val route363 = when {"
assert s.count(old)==1
s=s.replace(old,old+'''
                awgOwnerLab&&state363?.localReady==true -> "awg_with_local_youtube"
                awgOwnerLab -> "awg"
''',1)
old="        engine.diagnostics(probePort)\n    } catch (e: CancellationException)"
assert s.count(old)==1
s=s.replace(old,'''        if(awgOwnerLab)"AWG running=${awgLab.isRunning()} decrypted_payload_bytes=${awgLab.receivedBytes()}"
        else engine.diagnostics(probePort)
    } catch (e: CancellationException)''',1)
service.write_text(s)
print("AWG_FRESH_INSTALL_HOME_CONTROL_AND_POWER_DIAGNOSTICS_APPLIED")
