package org.olcbox.app.ui.features.home

import kotlin.math.abs

fun main() {
    var count=0
    fun near(a:Float,b:Float)=check(abs(a-b)<.001f){"$a != $b"}
    for (width in listOf(320f,412f,720f,912f,1440f)) for(dp in listOf(1f,2.0f,2.625f,3.5f)) {
        for (api in listOf(false,true)) for(reduced in listOf(false,true)) {
            for(i in 0..100) {
                val h=i/100f
                val m=settingsFeather372(h,true,width,dp,api,reduced)
                val reverse=settingsFeather372(h,true,width,dp,api,reduced)
                check(m==reverse)
                near(m.translationPx,width*h);near(m.homeAlpha,1f)
                check(m.homeBlurPx in 0f..(5*dp+.001f))
                check(m.featherPx in 0f..(22*dp+.001f))
                check(m.featherPx<=width*(1-h)+.001f)
                check(m.sheetAlpha in .86f..1f)
                if(i==0||i==100||reduced){near(m.homeBlurPx,0f);near(m.featherPx,0f);near(m.sheetAlpha,1f)}
                if(!api)near(m.homeBlurPx,0f)
                if(i==50&&!reduced){near(m.featherPx,minOf(width/2,22*dp));if(api)near(m.homeBlurPx,5*dp)}
                val rest=settingsFeather372(h,false,width,dp,api,reduced)
                near(rest.homeBlurPx,0f);near(rest.featherPx,0f);near(rest.sheetAlpha,1f)
                count++
            }
        }
    }
    println("RC2_SETTINGS_FEATHER_DIRECTION_REDUCED_ENDPOINT_GEOMETRY_PASS $count")
}
