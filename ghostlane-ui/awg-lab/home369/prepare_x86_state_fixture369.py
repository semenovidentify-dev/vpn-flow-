#!/usr/bin/env python3
"""Add proof-only state injection to the ephemeral x86 DEBUG source tree.
Never call in ARM64 release build. No action may start a VPN or touch real credentials.
"""
from pathlib import Path
import sys,xml.etree.ElementTree as ET
p=Path(sys.argv[1]);
receiver=p/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/UiStateFixture369.kt'
assert not receiver.exists()
receiver.write_text('''package org.olcbox.app.ui.activities

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import org.olcbox.app.vpn.VpnStatus
import org.olcbox.app.vpn.SystemVpnMode
import org.olcbox.app.vpn.service.OlcboxVpnState
import org.olcbox.app.vpn.service.engine.AwgControlLab

/** Ephemeral x86-only rendering probe. Does not run the service, own TUN,
 * contact a peer, change application settings or start/stop VPN. */
public class UiStateFixture369:BroadcastReceiver(){
    override fun onReceive(context:Context,intent:Intent){
        require(intent.action=="org.olcbox.app.proof.UI_STATE_369")
        val wifi=AwgControlLab.State.valueOf(requireNotNull(intent.getStringExtra("wifi")))
        val lte=AwgControlLab.State.valueOf(requireNotNull(intent.getStringExtra("lte")))
        val global=when(requireNotNull(intent.getStringExtra("global"))){
            "Disconnected"->VpnStatus.Disconnected
            "Connecting"->VpnStatus.Connecting
            "Connected"->VpnStatus.Connected
            "Reconnecting"->VpnStatus.Reconnecting
            "Stopping"->VpnStatus.Stopping
            "Error"->VpnStatus.Error("Synthetic rendering proof")
            else->error("Unknown synthetic status")
        }
        AwgControlLab.publish(wifi)
        AwgControlLab.publishRtc(lte)
        OlcboxVpnState.setSystemVpnMode(if(intent.getBooleanExtra("managed",false))SystemVpnMode(true,true)else null)
        OlcboxVpnState.setStatus(global)
        resultCode=369
    }
}
''')
manifest=p/'androidApp/src/debug/AndroidManifest.xml';manifest.parent.mkdir(parents=True,exist_ok=True)
ns='http://schemas.android.com/apk/res/android';ET.register_namespace('android',ns)
root=ET.parse(manifest).getroot() if manifest.exists() else ET.Element('manifest')
app=root.find('application')
if app is None:app=ET.SubElement(root,'application')
name='org.olcbox.app.ui.activities.UiStateFixture369';assert not any(x.get('{'+ns+'}name')==name for x in app.iter('receiver'))
ET.SubElement(app,'receiver',{ '{'+ns+'}name':name,'{'+ns+'}exported':'true','{'+ns+'}permission':'android.permission.DUMP'})
ET.ElementTree(root).write(manifest,encoding='utf-8',xml_declaration=True)
print('AWG_X86_DEBUG_ONLY_UI_STATE_FIXTURE_PREPARED')
