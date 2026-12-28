package org.olcbox.app.ui.activities

fun main(){
    val p=SettingsOpenGesture369
    fun eligible(open:Boolean,x:Float,y:Float)=p.eligible(open,x,y,400f,800f,24f,112f,180f)
    check(eligible(true,200f,450f));check(!eligible(false,200f,450f))
    for(x in listOf(0f,20f,381f,400f))check(!eligible(true,x,450f))
    for(y in listOf(0f,100f,500f,700f,800f))check(!eligible(true,200f,y))
    check(p.eligibleArtwork(true,370f,400f,24f))
    check(!p.eligibleArtwork(true,390f,400f,24f))
    check(!p.eligibleArtwork(true,20f,400f,24f))
    check(!p.eligibleArtwork(false,370f,400f,24f))
    check(!p.eligibleArtwork(true,20f,40f,24f))
    check(p.intention(-4f,1f,8f)==SettingsOpenGesture369.Intent.Wait)
    check(p.intention(-10f,0f,8f)==SettingsOpenGesture369.Intent.Open)
    check(p.intention(-10f,9f,8f)==SettingsOpenGesture369.Intent.Wait)
    check(p.intention(-10f,20f,8f)==SettingsOpenGesture369.Intent.Reject)
    check(p.intention(15f,1f,8f)==SettingsOpenGesture369.Intent.Reject)
    check(p.intention(1f,18f,8f)==SettingsOpenGesture369.Intent.Reject)
    check(!SettingsMotionPolicy.shouldCommit(.08f,12f,100f,false))
    check(SettingsMotionPolicy.shouldCommit(.2f,60f,100f,false))
    check(!SettingsMotionPolicy.shouldCommit(.7f,200f,500f,true))
    println("SETTINGS_369_HORIZONTAL_OPEN_POLICY_PASS")
}
