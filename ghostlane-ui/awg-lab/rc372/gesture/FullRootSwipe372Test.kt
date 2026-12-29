package org.olcbox.app.ui.activities
fun main(){
    for((w,h) in listOf(1080f to 2340f,912f to 2048f,720f to 1280f)){
        val b=SettingsOpenGesture369.safeRootBounds(SettingsOpenGesture369.Bounds(0f,0f,w,h),
            42f,42f,70f,70f,50f,20f)
        for(y in listOf(h*.35f,h*.78f,h*.86f,h*.91f))
            check(SettingsOpenGesture369.eligible(true,w*.5f,y,b))
        check(!SettingsOpenGesture369.eligible(true,10f,h*.78f,b))
        check(!SettingsOpenGesture369.eligible(true,w-10f,h*.78f,b))
        check(!SettingsOpenGesture369.eligible(true,w*.5f,20f,b))
        check(!SettingsOpenGesture369.eligible(true,w*.5f,h-10f,b))
        check(SettingsOpenGesture369.intention(-100f,0f,8f)==SettingsOpenGesture369.Intent.Open)
        check(SettingsOpenGesture369.intention(100f,0f,8f)==SettingsOpenGesture369.Intent.Reject)
        check(SettingsOpenGesture369.intention(2f,100f,8f)==SettingsOpenGesture369.Intent.Reject)
        check(!SettingsOpenGesture369.shouldCommitOpening(.03f,22f,44f,false))
        check(SettingsOpenGesture369.shouldCommitOpening(.3f,100f,0f,false))
        check(!SettingsOpenGesture369.shouldCommitOpening(.6f,180f,0f,true))
    }
    println("RC2_FULL_ROOT_CTA_AND_NATIVE_GESTURE_BOUNDS_PASS")
}
