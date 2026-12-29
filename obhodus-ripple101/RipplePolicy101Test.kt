package org.olcbox.app.ui.features.home
fun main(){
    var count=0
    for(actual in RingMode37.entries)for(prev in RippleStage101.entries)
      for(visible in listOf(false,true))for(reduced in listOf(false,true))for(ready in listOf(false,true)){
        val stage=rippleStage101(actual,prev,visible,reduced,ready)
        check(rippleMayShowLime101(actual)==(actual==RingMode37.On))
        if(actual==RingMode37.Off)check(stage==RippleStage101.Off)
        if(actual==RingMode37.Pending)check(stage==if(visible&&!reduced)RippleStage101.Pending else RippleStage101.PendingStill)
        if(actual==RingMode37.On)check(stage==if(visible&&!reduced&&ready&&prev==RippleStage101.Pending)RippleStage101.Finishing else RippleStage101.On)
        if(!visible||reduced||actual==RingMode37.Off)check(!rippleNeedAtlases101(visible,stage))
        count++
      }
    for(ms in 0..100_000 step 7){
        val s=rippleSample101(ms.toFloat(),RipplePendingFrames101,true)
        check(s.first in 0 until RipplePendingFrames101&&s.second==(s.first+1)%RipplePendingFrames101&&s.alpha in 0f..1f)
        count++
    }
    var oldF=0f;var oldB=0f
    for(ms in 0..1260){
        val s=rippleFinishSample101(ms.toFloat());val f=rippleFrostBlend101(ms.toFloat());val b=rippleFinishBlend101(ms.toFloat())
        check(s.first in 0 until RippleFinishFrames101&&s.second in 0 until RippleFinishFrames101&&s.alpha in 0f..1f)
        check(f>=oldF&&b>=oldB); oldF=f;oldB=b
        count++
    }
    check(rippleFinishSample101(0f).first==0&&rippleFinishSample101(1260f).first==11)
    check(rippleFinishBlend101(1260f)==1f&&rippleFrostBlend101(1260f)==1f)
    check(rippleSample101(RipplePendingFrames101*RippleSampleMillis101,RipplePendingFrames101,true).first==0)
    // 12h wait remains bounded by modulo; no fake final stage.
    val long=rippleSample101(12f*60*60*1000,RipplePendingFrames101,true)
    check(long.first in 0 until RipplePendingFrames101)
    println("OBHODUS101_RIPPLE_LIFECYCLE_CONFIRM_CANCEL_REDUCED_FRAME_MATRIX_PASS $count")
}
