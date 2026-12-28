package org.olcbox.app.vpn.service
fun main(){
 val start=longArrayOf(100,20,5,1000,40,800)
 val end=longArrayOf(125,21,5,1100,38,790)
 check(awgRuntimeDelta367(start,end,500)=="Go runtime estimate: interval_ms=500 user_ms=25 gc_ms=1 scavenge_ms=0 allocated_bytes=100 goroutines=38 heap_objects_bytes=790")
 check(awgRuntimeDelta367(start,end,-1)==null)
 check(awgRuntimeDelta367(start,longArrayOf(99,21,5,1100,38,790),500)==null)
 check(awgRuntimeDelta367(start,longArrayOf(125,21,5,1100,-1,790),500)==null)
 check(awgRuntimeDelta367(start,longArrayOf(125),500)==null)
 println("AWG_RUNTIME_METRIC_DELTA_AND_RESET_MATRIX_PASS")
}
