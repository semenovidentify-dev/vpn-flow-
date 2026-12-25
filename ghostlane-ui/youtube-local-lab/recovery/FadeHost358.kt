package org.olcbox.app.ui.activities

fun main() {
    check(SettingsBackdropFade358.opacity(1f)==0f)
    check(SettingsBackdropFade358.opacity(Float.NaN)==0f)
    check(kotlin.math.abs(SettingsBackdropFade358.opacity(0f)-SettingsBackdropFade358.MAX_OPACITY)<0.0001f)
    val values=(1000 downTo 0).map{SettingsBackdropFade358.opacity(it/1000f)}
    check(values.zipWithNext().all{(a,b)->b>=a})
    check(values.all{it>=0f && it<=SettingsBackdropFade358.MAX_OPACITY+0.000001f})
    println("OBHODUS_358_OPACITY_ONLY_HOST_PASS")
}
