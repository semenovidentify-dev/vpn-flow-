package org.olcbox.app.ui.activities
fun main(){
    check(SettingsBackdropBlur359.radiusDp(SettingsBackdropMotion348.step(1f))==0f)
    check(SettingsBackdropBlur359.radiusDp(SettingsBackdropMotion348.step(0f))==8f)
    check(SettingsBackdropBlur359.radiusDp(100)==8f)
    val ramp=(1000 downTo 0).map{SettingsBackdropBlur359.radiusDp(SettingsBackdropMotion348.step(it/1000f))}
    check(ramp.zipWithNext().all{(a,b)->b>=a && b-a<=1f})
    println("OBHODUS_359_BOUNDED_BLUR_HOST_PASS")
}
