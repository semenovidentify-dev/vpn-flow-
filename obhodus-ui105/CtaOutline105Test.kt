package org.olcbox.app.ui.features.home
fun main(){
    check(CtaOutlineLimeArgb104==0xFFCED5D1)
    check(CtaOutlineNeutralArgb104==0xFFD6DDD8)
    check(CtaSecondaryArgb103==0xFFF8FAF9&&CtaInkArgb103==0xFF35451E)
    val a=ctaBorderTone104(CtaTone103.LightSecondary,true,true,false,null,true,false,false)
    val s=ctaBorderTone104(CtaTone103.LightSecondary,true,false,true,true,false,false,false)
    val c=ctaBorderTone104(CtaTone103.LightSecondary,true,false,true,false,true,false,false)
    val t=ctaBorderTone104(CtaTone103.Lime,true,false,false,null,false,false,false)
    check(a==BorderTone104.MutedLimeOutline&&s==a)
    check(c==BorderTone104.NeutralSecondary&&t==BorderTone104.LimePrimary)
    check(ctaSurfaceDuration103(true,CtaTone103.LightSecondary)==160&&ctaSurfaceDuration103(true,CtaTone103.Lime)==160)
    println("OBHODUS105_LIGHT_GRAY_CONNECTED_STOP_TONE_ONLY_PASS")
}
