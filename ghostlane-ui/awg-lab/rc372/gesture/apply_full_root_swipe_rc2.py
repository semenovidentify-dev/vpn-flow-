#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidMainScreen.kt'
s=p.read_text()
old="""            if(opening){
                val artRect=artworkBounds369.value?:return@awaitEachGesture
                val limits=SettingsOpenGesture369.measuredBounds(rootRect.left,rootRect.right,
                    SettingsOpenGesture369.Bounds(artRect.left,artRect.top,artRect.right,artRect.bottom),
                    left,right,24.dp.toPx(),8.dp.toPx(),32.dp.toPx())
                if(!SettingsOpenGesture369.eligible(true,x,y,limits))return@awaitEachGesture
            } else {
                // Both system edges remain Android Back; interior horizontal gestures
                // can leave only the root settings screen. Vertical scrolling is untouched.
                if(x < rootRect.left+maxOf(24.dp.toPx(),left+8.dp.toPx()) ||
                    x > rootRect.right-maxOf(24.dp.toPx(),right+8.dp.toPx()))return@awaitEachGesture
            }"""
new="""            // The whole safe interior may open settings, including the CTA and status.
            // System status/navigation and both Back edges remain native; a tap and
            // vertical scrolling stay with their child. Only a direction-qualified
            // horizontal drag is consumed at the Initial pass, before a CTA can click.
            val bars=androidx.core.view.ViewCompat.getRootWindowInsets(settingsHapticView)
                ?.getInsets(androidx.core.view.WindowInsetsCompat.Type.systemBars())
            val limits=SettingsOpenGesture369.safeRootBounds(
                SettingsOpenGesture369.Bounds(rootRect.left,rootRect.top,rootRect.right,rootRect.bottom),
                left,right,maxOf((insets?.top?:0).toFloat(),(bars?.top?:0).toFloat()),
                maxOf((insets?.bottom?:0).toFloat(),(bars?.bottom?:0).toFloat()),
                24.dp.toPx(),8.dp.toPx())
            if(!SettingsOpenGesture369.eligible(opening||closing,x,y,limits))return@awaitEachGesture"""
assert s.count(old)==1,'RC1 artwork gesture anchor missing'
s=s.replace(old,new)
s=s.replace('// Keep the proven screen-root drag recognizer. The passive art reports\n    // actual measured bounds; there is no competing child pointer recognizer\n    // or arbitrary height fraction that could reject the short-screen swipe.',
'''// Use a single root recognizer for both directions. The passive art
    // still reports layout bounds; opening now covers the entire safe viewport.''')
p.write_text(s)
g=root/'sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/activities/SettingsOpenGesture369.kt'
s=g.read_text()
anchor='    fun eligible(opening:Boolean,x:Float,y:Float,bounds:Bounds):Boolean=opening&&'
assert s.count(anchor)==1
addition='''    /** Full viewport, leaving system gestures and bars to Android. */
    fun safeRootBounds(root:Bounds,systemLeft:Float,systemRight:Float,topInset:Float,
        bottomInset:Float,edge:Float,insetMargin:Float):Bounds=Bounds(
        root.left+maxOf(edge,systemLeft+insetMargin),root.top+topInset,
        root.right-maxOf(edge,systemRight+insetMargin),root.bottom-bottomInset)
'''
g.write_text(s.replace(anchor,addition+anchor))
print('RC2_FULL_ROOT_SWIPE_SAFE_NATIVE_EDGES_SOURCE_PASS')
