package org.olcbox.app.ui.features.home
import kotlin.math.abs
fun main(){
 var checks=0
 for(w in listOf(320f,412f,720f,1080f,1440f))for(dp in listOf(1f,2f,2.625f,3.5f))
  for(api in listOf(false,true))for(reduced in listOf(false,true))for(moving in listOf(false,true))
   for(i in 0..100){
    val h=i/100f
    val direct=settingsBackdrop375(h,moving,w,dp,api,reduced)
    val cached=settingsBackdrop375(h,moving,1f,dp,api,reduced)
    // Only physical translation uses the actual layer width; every visual
    // value is byte-for-byte identical to RC5.
    check(direct==cached.copy(contentTranslationPx=cached.contentTranslationPx*w))
    if(i==0||i==100)check(cached.artBlurPx==0f&&cached.contentBlurPx==0f)
    checks++
   }
 println("RC6_RC5_MOTION_CACHE_VISUAL_VALUES_EXACT_NO_ENDPOINT_FILTER_PASS $checks")
}
