package org.olcbox.app.ui.features.home

/** Presentation-only transition states. No service state is changed. */
internal enum class RippleStage102 { Off, PendingStill, Pending, Finishing, Returning, OnBlend, On }
internal const val RippleReturnMillis102=260f
internal const val RippleOnBlendMillis102=240f
internal const val StopIntentTimeout102=12_000L

internal fun stopTerminal102(global:ObhodusPhase,wifi:ObhodusPhase,lte:ObhodusPhase):Boolean {
    fun terminal(p:ObhodusPhase)=p==ObhodusPhase.Disconnected||p==ObhodusPhase.Failed
    return terminal(global)&&terminal(wifi)&&terminal(lte)
}
internal fun stopPresentation102(requested:Boolean,global:ObhodusPhase,wifi:ObhodusPhase,lte:ObhodusPhase)=
    if(requested&&!stopTerminal102(global,wifi,lte))ObhodusPhase.Stopping else global

internal fun rippleNext102(actual:RingMode37,previous:RippleStage102,visible:Boolean,reduced:Boolean,ready:Boolean):RippleStage102 {
    if(!visible||reduced)return when(actual){
        RingMode37.Off->RippleStage102.Off
        RingMode37.Pending->RippleStage102.PendingStill
        RingMode37.On->RippleStage102.On
    }
    return when(actual){
        RingMode37.Off->when(previous){
            RippleStage102.Pending,RippleStage102.Finishing,RippleStage102.OnBlend,RippleStage102.On,RippleStage102.Returning->RippleStage102.Returning
            else->RippleStage102.Off
        }
        RingMode37.Pending->when(previous){
            RippleStage102.Finishing,RippleStage102.OnBlend,RippleStage102.On,RippleStage102.Returning->RippleStage102.Returning
            else->RippleStage102.Pending
        }
        RingMode37.On->when(previous){
            RippleStage102.Returning->RippleStage102.Returning
            RippleStage102.Pending->if(ready)RippleStage102.Finishing else RippleStage102.OnBlend
            RippleStage102.PendingStill->RippleStage102.OnBlend
            else->RippleStage102.On
        }
    }
}
internal fun rippleAfterReturn102(actual:RingMode37)=when(actual){
    RingMode37.Off->RippleStage102.Off
    RingMode37.Pending->RippleStage102.Pending
    RingMode37.On->RippleStage102.OnBlend
}
internal fun rippleNeedsAtlas102(visible:Boolean,stage:RippleStage102,returnFrom:RippleStage102,onBlendPending:Boolean)=visible&&when(stage){
    RippleStage102.Pending,RippleStage102.Finishing->true
    RippleStage102.Returning->returnFrom==RippleStage102.Pending||returnFrom==RippleStage102.Finishing||
        returnFrom==RippleStage102.OnBlend&&onBlendPending
    RippleStage102.OnBlend->onBlendPending
    else->false
}
internal fun rippleReturnAlpha102(ms:Float)=rippleEase101(ms/RippleReturnMillis102)
internal fun rippleOnBlendAlpha102(ms:Float)=rippleEase101(ms/RippleOnBlendMillis102)
/** Only native confirmed state can retain chroma; a return is always neutral. */
internal fun rippleNeutral102(actual:RingMode37,stage:RippleStage102)=actual!=RingMode37.On||stage==RippleStage102.Returning
