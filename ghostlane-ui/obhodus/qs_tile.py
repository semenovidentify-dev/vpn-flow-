"""Monochrome QS glyphs at actual 24dp scale. Presentation only."""
TILE = "androidApp/src/main/kotlin/org/olcbox/app/QuickSettingsTileService.kt"
RES = "androidApp/src/main/res/"
NS = 'xmlns:android="http://schemas.android.com/apk/res/android"'
def one(s,old,new):
    assert s.count(old)==1, ("QS tile anchor",old,s.count(old))
    return s.replace(old,new,1)

def patch_tile(s):
    s=one(s,"    private var scope: CoroutineScope? = null",
        "    private var scope: CoroutineScope? = null\n    private var lastIconConnected: Boolean? = null")
    s=one(s,"        super.onStartListening()",
        "        super.onStartListening()\n        lastIconConnected = null")
    s=one(s,"        tile.icon = android.graphics.drawable.Icon.createWithResource(this, R.drawable.vpnflow_qs_tile)", """        // Use the real connected status, not the optimistic active tile state.
        // On first observation use a static icon; animate only an observed change.
        val connected = status is VpnStatus.Connected
        val previous = lastIconConnected
        if (previous != connected) {
            val icon = if (connected) {
                if (previous == null) R.drawable.obhodus_qs_on else R.drawable.obhodus_qs_enable
            } else {
                if (previous == null) R.drawable.vpnflow_qs_tile else R.drawable.obhodus_qs_disable
            }
            tile.icon = android.graphics.drawable.Icon.createWithResource(this, icon)
            lastIconConnected = connected
        }""")
    return s

# Optical redraw of the same portal cat, not a reduced launcher image.
# All paths remain inside 1..23 of the 24dp viewport, solid white alpha mask.
HEAD = "M5.2 18.1 C3.8 15.7 5.2 12.7 6.3 10.1 L7.4 6.1 Q7.8 4.4 9.1 5.6 L11.4 7.6 H14.4 L16.7 5.6 Q18 4.4 18.4 6.1 L19.5 10.1 C20.6 12.8 21.7 15.7 20.1 18.1 Q12.6 21 5.2 18.1 Z"
EYES = "M10 12.1 A1.1 1.1 0 1 1 10 14.3 A1.1 1.1 0 1 1 10 12.1 Z M15.4 12.1 A1.1 1.1 0 1 1 15.4 14.3 A1.1 1.1 0 1 1 15.4 12.1 Z M11.8 15 H13.6 Q14.2 15 14.2 15.6 Q14.2 16.2 13.6 16.2 H11.8 Q11.2 16.2 11.2 15.6 Q11.2 15 11.8 15 Z"
PORTAL = "M4.6 14.8 C2.4 15.5 1.2 16.6 1.2 17.7 C1.2 20.6 6.3 22 12.6 22 C18.9 22 23 20.4 23 17.7 C23 16.4 21.9 15.6 20.2 15 L20.3 16.8 C21 17.1 21.4 17.4 21.4 17.7 C21.4 19 17.5 20.4 12.6 20.4 C7.2 20.4 2.8 19 2.8 17.7 C2.8 17.3 3.4 16.9 4.4 16.5 Z"
RAYS = "M19.2 2.1 Q19.4 1.4 20.1 1.6 Q20.8 1.8 20.6 2.5 L20 4.3 Q19.8 5 19.1 4.8 Q18.4 4.6 18.6 3.9 Z M22 4.4 Q22.5 4 23 4.5 Q23.5 5 23 5.5 L21.6 6.7 Q21.1 7.1 20.6 6.6 Q20.1 6.1 20.6 5.6 Z"
GLASSES = "M5.6 11.3 H10.6 Q11.7 11.3 12.7 12 Q13.7 11.3 14.8 11.3 H20 Q20.7 11.3 20.7 12 Q20.7 12.7 20 12.7 H19.4 Q19.2 16 16.6 16 H15.6 Q13.8 16 13.3 13.8 Q12.7 12.8 12.1 13.8 Q11.6 16 9.8 16 H8.8 Q6.2 16 6 12.7 H5.6 Q4.9 12.7 4.9 12 Q4.9 11.3 5.6 11.3 Z"
STAR = "M20.2 1.2 Q20.8 3.4 23 4 Q20.8 4.6 20.2 6.8 Q19.6 4.6 17.4 4 Q19.6 3.4 20.2 1.2 Z"

def vector(on):
    parts=[f'<vector {NS} android:width="24dp" android:height="24dp" android:viewportWidth="24" android:viewportHeight="24">']
    parts.append(f'<path android:pathData="{HEAD}" android:fillColor="#00000000" android:strokeColor="#FFFFFFFF" android:strokeWidth="1.7" android:strokeLineJoin="round" android:strokeLineCap="round"/>')
    for name,d,active in [("portal",PORTAL,not on),("rays",RAYS,not on),("eyes",EYES,not on),("glasses",GLASSES,on),("star",STAR,on)]:
        parts.append(f'<path android:name="{name}" android:pathData="{d}" android:fillColor="#FFFFFFFF" android:fillAlpha="{1 if active else 0}"/>')
    return "\n".join(parts+["</vector>",""])

def animated(on):
    drawable="obhodus_qs_on" if on else "vpnflow_qs_tile"
    parts=[f'<animated-vector {NS} android:drawable="@drawable/{drawable}">']
    for name,active in [("portal",not on),("rays",not on),("eyes",not on),("glasses",on),("star",on)]:
        direction="in" if active else "out"
        parts.append(f'<target android:name="{name}" android:animation="@animator/obhodus_qs_fade_{direction}"/>')
    return "\n".join(parts+["</animated-vector>",""])

def animator(enter):
    # Explicit endpoints; base vector is always the final static state.
    # No repeatCount or duration loop. SystemUI owns animation playback.
    return f'<objectAnimator {NS} android:propertyName="fillAlpha" android:valueFrom="{0 if enter else 1}.0" android:valueTo="{1 if enter else 0}.0" android:valueType="floatType" android:duration="200" android:interpolator="@android:interpolator/fast_out_slow_in"/>\n'

def resources():
    return {RES+"drawable/vpnflow_qs_tile.xml":vector(False),
        RES+"drawable/obhodus_qs_on.xml":vector(True),
        RES+"drawable/obhodus_qs_enable.xml":animated(True),
        RES+"drawable/obhodus_qs_disable.xml":animated(False),
        RES+"animator/obhodus_qs_fade_in.xml":animator(True),
        RES+"animator/obhodus_qs_fade_out.xml":animator(False)}
