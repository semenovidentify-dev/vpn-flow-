package org.olcbox.app.ui.features.home

internal enum class BorderTone104 { LimePrimary, MutedLimeOutline, NeutralSecondary, NeutralDisabled }
internal const val CtaOutlineLimeArgb104=0xFF98B63C
internal const val CtaOutlineNeutralArgb104=0xFFD6DDD8

/** The accepted stop carries the actual displayed origin (confirmed Stop
 * versus genuine Cancel). External stopping may use the last visible
 * confirmed state. Material/dispatch from 1.0.3 is otherwise unchanged. */
internal fun ctaBorderTone104(tone:CtaTone103,raised:Boolean,active:Boolean,stopping:Boolean,
                             acceptedOrigin:Boolean?,previousActive:Boolean,blocked:Boolean,systemManaged:Boolean):BorderTone104 {
    val confirmedOutline=raised&&!blocked&&!systemManaged&&
        (active||stopping&&(acceptedOrigin?:previousActive))
    return when(tone){
        CtaTone103.Lime->BorderTone104.LimePrimary
        CtaTone103.LightSecondary->if(confirmedOutline)BorderTone104.MutedLimeOutline else BorderTone104.NeutralSecondary
        CtaTone103.Neutral->BorderTone104.NeutralDisabled
    }
}
