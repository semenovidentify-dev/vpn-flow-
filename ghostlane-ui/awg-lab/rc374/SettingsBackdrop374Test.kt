package org.olcbox.app.ui.features.home
import kotlin.math.abs
fun main(){
 var checks=0
 fun near(a:Float,b:Float)=check(abs(a-b)<.002f){"$a != $b"}
 for(w in listOf(320f,412f,720f,1080f,1440f))for(dp in listOf(1f,2f,2.625f,3.5f))
  for(api in listOf(false,true))for(reduced in listOf(false,true)){
   var priorVeil=0f;var priorControls=1f;var priorContent=0f
   for(i in 0..100){
    val h=1f-i/100f;val o=1f-h
    val m=settingsBackdrop374(h,true,w,dp,api,reduced)
    check(m==settingsBackdrop374(h,true,w,dp,api,reduced))
    near(m.contentTranslationPx,w*h)
    check(m.backdropAlpha in 0f..1f && m.contentAlpha in 0f..1f && m.homeControlsAlpha in 0f..1f)
    check(m.backdropAlpha+.001f>=priorVeil&&m.contentAlpha+.001f>=priorContent&&m.homeControlsAlpha<=priorControls+.001f)
    priorVeil=m.backdropAlpha;priorControls=m.homeControlsAlpha;priorContent=m.contentAlpha
    check(m.homeControlsAlpha==0f||m.contentAlpha==0f){"CTA and settings co-visible: $m"}
    if(!api||reduced){near(m.artBlurPx,0f);near(m.contentBlurPx,0f)}
    if(i==0){near(m.backdropAlpha,0f);near(m.homeControlsAlpha,1f);near(m.contentAlpha,0f);near(m.artBlurPx,0f);near(m.contentBlurPx,0f)}
    if(i==100){near(m.backdropAlpha,1f);near(m.homeControlsAlpha,0f);near(m.contentAlpha,1f);near(m.artBlurPx,0f);near(m.contentBlurPx,0f)}
    if(i==50&&!reduced){check(m.backdropAlpha>.7f);near(m.homeControlsAlpha,0f);check(m.contentAlpha>0f&&m.contentAlpha<.5f);if(api){check(m.artBlurPx>5*dp);check(m.contentBlurPx>5*dp)}}
    val rest=settingsBackdrop374(h,false,w,dp,api,reduced)
    near(rest.artBlurPx,0f);near(rest.contentBlurPx,0f)
    checks++
   }
  }
 println("RC4_STATIONARY_VEIL_NO_CTA_OVERLAP_REVERSAL_ENDPOINT_REDUCED_PASS $checks")
 for(i in listOf(0,20,40,50,60,80,100)){
  val m=settingsBackdrop374(1-i/100f,true,1080f,2.625f,true,false)
  println("PREVIEW $i ${m.contentTranslationPx} ${m.backdropAlpha} ${m.homeControlsAlpha} ${m.artBlurPx} ${m.contentAlpha} ${m.contentBlurPx}")
 }
}
