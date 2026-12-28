package org.olcbox.app.vpn.service
/** Go CPU classes are runtime estimates; never claim process thread CPU or battery. */
internal fun awgRuntimeDelta367(start:LongArray,end:LongArray,elapsed:Long):String? {
 if(start.size!=6||end.size!=6||elapsed<0||start.any{it<0L}||end.any{it<0L})return null
 if((0..3).any{end[it]<start[it]})return null
 return "Go runtime estimate: interval_ms=$elapsed user_ms=${end[0]-start[0]} gc_ms=${end[1]-start[1]} scavenge_ms=${end[2]-start[2]} allocated_bytes=${end[3]-start[3]} goroutines=${end[4]} heap_objects_bytes=${end[5]}"
}
