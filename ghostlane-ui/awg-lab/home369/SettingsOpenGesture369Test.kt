package org.olcbox.app.ui.activities

fun main(){
    val p=SettingsOpenGesture369
    // Actual tall and short emulator bounds. OS right inset was 78px on
    // 1080x2340; the old arbitrary height fraction failed the short swipe.
    val short=p.measuredBounds(0f,1080f,SettingsOpenGesture369.Bounds(0f,189f,1080f,1520f),78f,78f,63f,21f,84f)
    check(p.eligible(true,850f,1000f,short))
    check(p.eligible(true,820f,1000f,short))
    check(!p.eligible(true,1000f,1000f,short))
    check(!p.eligible(true,850f,100f,short))
    check(!p.eligible(true,850f,1490f,short))
    check(!p.eligible(true,850f,1650f,short))
    check(!p.eligible(false,850f,1000f,short))
    val tall=p.measuredBounds(0f,1080f,SettingsOpenGesture369.Bounds(0f,200f,1080f,1940f),78f,78f,63f,21f,84f)
    check(p.eligible(true,850f,1000f,tall))
    check(p.eligible(true,850f,1600f,tall))
    check(!p.eligible(true,850f,2000f,tall))
    val compact=p.measuredBounds(0f,720f,SettingsOpenGesture369.Bounds(0f,169f,720f,990f),60f,60f,48f,16f,64f)
    check(p.eligible(true,540f,600f,compact))
    check(!p.eligible(true,540f,1080f,compact))
    val tablet=p.measuredBounds(0f,1600f,SettingsOpenGesture369.Bounds(300f,100f,1300f,1500f),60f,60f,48f,16f,64f)
    check(!p.eligible(true,1450f,600f,tablet))
    check(p.eligible(true,1200f,600f,tablet))
    check(p.intention(-4f,1f,8f)==SettingsOpenGesture369.Intent.Wait)
    check(p.intention(-10f,0f,8f)==SettingsOpenGesture369.Intent.Open)
    check(p.intention(-10f,9f,8f)==SettingsOpenGesture369.Intent.Wait)
    check(p.intention(-10f,20f,8f)==SettingsOpenGesture369.Intent.Reject)
    check(p.intention(15f,1f,8f)==SettingsOpenGesture369.Intent.Reject)
    check(p.intention(1f,18f,8f)==SettingsOpenGesture369.Intent.Reject)
    check(!SettingsMotionPolicy.shouldCommit(.08f,12f,100f,false))
    check(SettingsMotionPolicy.shouldCommit(.2f,60f,100f,false))
    check(!SettingsMotionPolicy.shouldCommit(.7f,200f,500f,true))
    val initial=p.fraction(-80.75f,21f,1080f)
    val partial=p.fraction(-125.75f,21f,1080f)
    val released=p.fraction(-570f,21f,1080f)
    // Exact failed emulator gesture was classified OPEN but saw only ~125px
    // before coalesced release. The deliberate physical displacement is enough,
    // and absolute release movement captures its full endpoint when delivered.
    check(initial>partial&&partial>released&&released<.52f)
    check(p.shouldCommitOpening(1f-partial,125.75f/2.625f,0f,false))
    check(p.shouldCommitOpening(1f-released,570f/2.625f,0f,false))
    check(!p.shouldCommitOpening(1f-p.fraction(-30f,21f,1080f),30f/2.625f,0f,false))
    check(!p.shouldCommitOpening(.6f,180f,0f,true))
    check(!p.shouldCommitOpening(.6f,180f,-800f,false))
    println("SETTINGS_369_HORIZONTAL_OPEN_POLICY_PASS")
}
