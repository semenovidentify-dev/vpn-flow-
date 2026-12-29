package org.olcbox.app.ui.features.home

/** The button's material tone is independent of tap availability.
 * Secondary is deliberately the same opaque white for active, cancel, and
 * accepted stop. Disabling only removes the action, never changes its alpha. */
internal enum class CtaTone103 { Lime, LightSecondary, Neutral }
internal data class CtaPresentation103(val enabled:Boolean,val tone:CtaTone103,
    val pressVisual:Boolean,val stopLabel:Boolean)
internal const val CtaSurfaceTweenMillis103=160
internal const val CtaSecondaryArgb103=0xFFF8FAF9
internal const val CtaInkArgb103=0xFF35451E
internal fun homeCtaPresentation103(raised:Boolean,eligible:Boolean,choice:AdaptiveChoice369,
    setup:SetupPresentation376,stopping:Boolean,blocked:Boolean,systemManaged:Boolean):CtaPresentation103 {
    val allowed=!blocked&&!systemManaged
    val enabled=eligible&&allowed&&!stopping
    val secondary=raised&&allowed&&(choice.active||choice.action==AdaptiveAction369.Cancel||stopping)
    val tone=when{
        secondary->CtaTone103.LightSecondary
        homeCtaAccent378(raised,enabled,choice,setup)->CtaTone103.Lime
        else->CtaTone103.Neutral
    }
    return CtaPresentation103(enabled,tone,enabled||secondary&&stopping,allowed&&stopping)
}
internal fun ctaSurfaceDuration103(raised:Boolean,tone:CtaTone103)=
    if(raised&&tone!=CtaTone103.Neutral)CtaSurfaceTweenMillis103 else 0
