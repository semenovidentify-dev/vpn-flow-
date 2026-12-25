#!/usr/bin/env python3
"""Preserve local built-in route on old Android; gate platform APIs by level."""
from pathlib import Path
import hashlib,sys
base=Path(sys.argv[1])/'sharedUI/src'
def checked(path,sha):
 p=base/path
 assert hashlib.sha256(p.read_bytes()).hexdigest()==sha,(p,'unexpected baseline')
 return p,p.read_text()
def one(s,a,b):
 assert s.count(a)==1,(a[:120],s.count(a))
 return s.replace(a,b,1)
p,s=checked('androidMain/kotlin/org/olcbox/app/vpn/YoutubeManualUpdate353.kt','ccf89e9e9a4d546beef956df817cbcd2eb8731f3697cfda5aeffa148ba659c86')
s=one(s,'import android.os.SystemClock','import android.os.SystemClock\nimport android.os.Build')
s=one(s,'    private fun store()=','    @androidx.annotation.RequiresApi(26)\n    private fun store()=')
s=one(s,'    fun lastWorkingCandidate(network:Network):TypedWorkingCandidate? {','''    fun lastWorkingCandidate(network:Network):TypedWorkingCandidate? {
        // java.nio.file is not present on API 24/25. Keep built-in strategy,
        // never try to load the external atomic store there.
        if (!YoutubePlatformSupport364.externalStore(Build.VERSION.SDK_INT)) return null''')
s=one(s,'    fun confirmedFailure(network:Network,program:TypedDpiProgram):Boolean {','''    fun confirmedFailure(network:Network,program:TypedDpiProgram):Boolean {
        if (!YoutubePlatformSupport364.externalStore(Build.VERSION.SDK_INT)) return false''')
s=one(s,'''        restore:suspend (TypedDpiProgram)->Boolean) {
        var chosen=prior''','''        restore:suspend (TypedDpiProgram)->Boolean) {
        if (!stillCurrent()) return
        if (!YoutubePlatformSupport364.externalStore(Build.VERSION.SDK_INT)) {
            phase(ManualUpdatePhase353.FailedRetained,null)
            return
        }
        var chosen=prior''')
p.write_text(s)
p,s=checked('androidMain/kotlin/org/olcbox/app/vpn/YoutubeWifiProfileKey353.kt','8ffb7c2605d84e8fcfc09ac05a9df2b0fbb92e5908eab79c076bb0a19d2bd41e')
s=one(s,'import android.net.wifi.WifiInfo','import android.net.wifi.WifiInfo\nimport android.os.Build')
s=one(s,'            val info=cap.transportInfo as? WifiInfo','''            // getTransportInfo was added in API 29. Older devices have no
            // authorized network identity from this path; use generic fallback.
            val info=if(YoutubePlatformSupport364.wifiIdentity(Build.VERSION.SDK_INT))
                wifiInfo29(cap) else null''')
s=one(s,'    fun key(context:Context,network:Network,create:Boolean):String? {','''    @androidx.annotation.RequiresApi(29)
    private fun wifiInfo29(cap:NetworkCapabilities):WifiInfo?=cap.transportInfo as? WifiInfo
    fun key(context:Context,network:Network,create:Boolean):String? {''')
p.write_text(s)
p=base/'commonMain/kotlin/org/olcbox/app/vpn/YoutubePlatformSupport364.kt'
assert not p.exists()
p.write_text('''package org.olcbox.app.vpn

/** Gate optional platform-only strategy store/identity. No permissions,
 * scanning or fallback to a weaker file write; built-in strategy stays usable. */
internal object YoutubePlatformSupport364 {
    fun externalStore(api: Int): Boolean = api >= 26
    fun wifiIdentity(api: Int): Boolean = api >= 29
}
''')
p=base/'commonTest/kotlin/org/olcbox/app/vpn/YoutubePlatformSupport364Test.kt'
assert not p.exists()
p.write_text('''package org.olcbox.app.vpn

import kotlin.test.Test
import kotlin.test.assertEquals

class YoutubePlatformSupport364Test {
    @Test fun optionalFeaturesHaveIndependentApiGates() {
        for (api in 24..37) {
            assertEquals(api in 26..37, YoutubePlatformSupport364.externalStore(api), "store API $api")
            assertEquals(api in 29..37, YoutubePlatformSupport364.wifiIdentity(api), "identity API $api")
        }
    }
}
''')
print("OBHODUS_364_YOUTUBE_PLATFORM_SOURCE PASS")
