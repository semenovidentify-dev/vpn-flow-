package org.olcbox.app.ui.features.home

import kotlin.math.floor

internal const val RipplePendingFrames101=17
internal const val RippleFinishFrames101=12
internal const val RippleSampleMillis101=1000f/12f
internal const val RippleIntroMillis101=180f
internal const val RipplePropagationMillis101=880f
internal const val RippleSettleMillis101=200f
internal const val RippleFinishMillis101=1260f

internal enum class RippleStage101 { Off, PendingStill, Pending, Finishing, On }
internal data class RippleFrame101(val first:Int,val second:Int,val alpha:Float)
internal fun rippleEase101(value:Float):Float {
    val p=value.coerceIn(0f,1f)
    return p*p*(3f-2f*p)
}
internal fun rippleSample101(ms:Float,count:Int,cyclic:Boolean):RippleFrame101 {
    val raw=ms.coerceAtLeast(0f)/RippleSampleMillis101
    val p=if(cyclic) raw%count else raw.coerceAtMost((count-1).toFloat())
    val i=floor(p).toInt()
    return RippleFrame101(i,if(cyclic)(i+1)%count else (i+1).coerceAtMost(count-1),p-i)
}
internal fun rippleFinishSample101(ms:Float)=rippleSample101(
    ((ms-RippleIntroMillis101)/RipplePropagationMillis101).coerceIn(0f,1f)*
        (RippleFinishFrames101-1)*RippleSampleMillis101,RippleFinishFrames101,false)
internal fun rippleFinishBlend101(ms:Float)=rippleEase101((ms-RippleIntroMillis101-RipplePropagationMillis101)/RippleSettleMillis101)
internal fun rippleFrostBlend101(ms:Float)=rippleEase101((ms-RippleIntroMillis101)/RipplePropagationMillis101)
internal fun rippleStage101(actual:RingMode37,previous:RippleStage101,visible:Boolean,reduced:Boolean,ready:Boolean)=when(actual){
    RingMode37.Off -> RippleStage101.Off
    RingMode37.Pending -> if(visible&&!reduced)RippleStage101.Pending else RippleStage101.PendingStill
    RingMode37.On -> if(visible&&!reduced&&ready&&previous==RippleStage101.Pending)RippleStage101.Finishing else RippleStage101.On
}
internal fun rippleNeedAtlases101(visible:Boolean,stage:RippleStage101)=
    visible&&(stage==RippleStage101.Pending||stage==RippleStage101.Finishing)
internal fun rippleMayShowLime101(actual:RingMode37)=actual==RingMode37.On
