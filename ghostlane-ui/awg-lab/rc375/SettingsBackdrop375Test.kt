package org.olcbox.app.ui.features.home
import kotlin.math.abs
fun main(){
 var checks=0
 fun near(a:Float,b:Float,tol:Float=.001f)=check(abs(a-b)<=tol){"$a != $b"}
 fun visible(m:SettingsBackdrop374)=m.homeControlsAlpha*(1f-m.backdropAlpha)
 for(w in listOf(320f,412f,720f,1080f,1440f))for(dp in listOf(1f,2f,2.625f,3.5f))
  for(api in listOf(false,true))for(reduced in listOf(false,true)){
   var prior=settingsBackdrop375(1f,true,w,dp,api,reduced)
   for(i in 0..100){
    val h=1f-i/100f;val o=1f-h
    val m=settingsBackdrop375(h,true,w,dp,api,reduced)
    val again=settingsBackdrop375(h,true,w,dp,api,reduced)
    check(m==again);near(m.contentTranslationPx,w*h)
    check(m.backdropAlpha in 0f..1f && m.contentAlpha in 0f..1f && m.homeControlsAlpha in 0f..1f)
    check(m.backdropAlpha+.001f>=prior.backdropAlpha&&m.contentAlpha+.001f>=prior.contentAlpha&&visible(m)<=visible(prior)+.001f)
    near(m.backdropAlpha+m.homeControlsAlpha,1f)
    // Complementary squared handoff: at the midpoint both are only 25% visible.
    check(minOf(visible(m),m.contentAlpha)<=.251f)
    near(visible(m),1f-m.backdropAlpha-m.backdropAlpha+m.backdropAlpha*m.backdropAlpha)
    if(i in 1..99){check(m.contentAlpha>0f && visible(m)>0f)}
    check(abs(visible(m)-visible(prior))<.035f && abs(m.contentAlpha-prior.contentAlpha)<.035f)
    check(abs(m.backdropAlpha-prior.backdropAlpha)<.016f)
    check(abs(m.artBlurPx-prior.artBlurPx)<=dp*1.1f+.001f && abs(m.contentBlurPx-prior.contentBlurPx)<=dp*1.4f+.001f)
    if(!api||reduced){near(m.artBlurPx,0f);near(m.contentBlurPx,0f)}
    if(i==0){near(m.backdropAlpha,0f);near(visible(m),1f);near(m.contentAlpha,0f);near(m.artBlurPx,0f);near(m.contentBlurPx,0f)}
    if(i==100){near(m.backdropAlpha,1f);near(visible(m),0f);near(m.contentAlpha,1f);near(m.artBlurPx,0f);near(m.contentBlurPx,0f)}
    if(i==50){near(m.backdropAlpha,.5f);near(visible(m),.25f);near(m.contentAlpha,.25f);if(api&&!reduced){near(m.artBlurPx,14f*dp);check(m.contentBlurPx>8f*dp)}}
    val rest=settingsBackdrop375(h,false,w,dp,api,reduced)
    near(rest.backdropAlpha,m.backdropAlpha);near(rest.homeControlsAlpha,m.homeControlsAlpha);near(rest.contentAlpha,m.contentAlpha)
    near(rest.artBlurPx,0f);near(rest.contentBlurPx,0f)
    prior=m;checks++
   }
   // Numerical endpoint derivatives at .001, normalized to layer amplitude.
   val nearClosed=settingsBackdrop375(.999f,true,w,dp,api,reduced)
   val nearOpen=settingsBackdrop375(.001f,true,w,dp,api,reduced)
   check(nearClosed.backdropAlpha/.001f<.01f)
   check((1f-nearOpen.backdropAlpha)/.001f<.01f)
   check(nearClosed.contentBlurPx/(18f*dp*.001f)<.05f)
   check(nearOpen.artBlurPx/(14f*dp*.001f)<.02f)
  }
 check(settingsSettleDuration375(0f)==250 && settingsSettleDuration375(.5f)==355 && settingsSettleDuration375(1f)==460)
 println("RC5_SHARED_PROGRESS_CONTINUOUS_MONOTONIC_REVERSAL_ENDPOINT_001_PASS $checks")
 for(i in listOf(0,10,20,30,40,50,60,70,80,90,100)){
  val m=settingsBackdrop375(1-i/100f,true,1080f,2.625f,true,false)
  println("SAMPLE $i ${m.contentTranslationPx} ${m.backdropAlpha} ${m.homeControlsAlpha} ${visible(m)} ${m.artBlurPx} ${m.contentAlpha} ${m.contentBlurPx}")
 }
}
