package org.olcbox.app.ui.features.home
import kotlin.math.abs
fun main() {
    var count=0
    fun near(a:Float,b:Float)=check(abs(a-b)<.002f){"$a != $b"}
    for(w in listOf(320f,412f,720f,1080f,1440f)) for(dp in listOf(1f,2f,2.625f,3.5f))
        for(api in listOf(false,true)) for(reduced in listOf(false,true)){
            var priorAlpha=0f
            var priorBlur=18f*dp
            for(i in 0..100){
                val h=1-i/100f
                val m=settingsContent373(h,true,w,dp,api,reduced)
                near(m.translationPx,w*h)
                check(m==settingsContent373(h,true,w,dp,api,reduced))
                check(m.sheetAlpha in 0f..1f && m.contentBlurPx>=0f)
                check(m.sheetAlpha+.001f>=priorAlpha)
                priorAlpha=m.sheetAlpha
                if(i==0){near(m.sheetAlpha,0f);near(m.contentBlurPx,0f);near(m.featherPx,0f)}
                else if(i==100){near(m.sheetAlpha,1f);near(m.contentBlurPx,0f);near(m.featherPx,0f)}
                else if(!reduced){
                    check(m.sheetAlpha<1f && m.sheetAlpha>0f)
                    if(api){check(m.contentBlurPx<=priorBlur+.001f && m.contentBlurPx>0f);priorBlur=m.contentBlurPx}
                }
                if(!api||reduced)near(m.contentBlurPx,0f)
                if(reduced)near(m.featherPx,0f)
                val stopped=settingsContent373(h,false,w,dp,api,reduced)
                near(stopped.sheetAlpha,if(i==0)0f else 1f);near(stopped.contentBlurPx,0f);near(stopped.featherPx,0f)
                count++
            }
        }
    println("RC3_FULL_SETTINGS_CONTENT_DIRECTION_ALPHA_BLUR_ENDPOINT_REDUCED_PASS $count")
}
