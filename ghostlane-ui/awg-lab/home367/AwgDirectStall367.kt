package org.olcbox.app.vpn.service.engine
import kotlin.math.abs
/** No additional probe or timer. Only demand with no payload and sufficiently
 * stale authenticated handshake can request the existing recovery path. */
internal class AwgDirectStall367(
 private val limit:Int=3,
 private val staleMs:Long=240_000L
){
 private var sample:Sample?=null
 private var streak=0
 private data class Sample(val tx:Long,val rx:Long,val elapsed:Long,val wall:Long)
 fun observe(tx:Long,rx:Long,elapsed:Long,wall:Long,handshake:()->Long):Boolean{
  val prev=sample
  sample=Sample(tx,rx,elapsed,wall)
  if(prev==null||tx<0||rx<0||tx<prev.tx||rx<prev.rx||elapsed<prev.elapsed||wall<prev.wall||
     abs((wall-prev.wall)-(elapsed-prev.elapsed))>5_000L){streak=0;return false}
  if(tx==prev.tx||rx>prev.rx){streak=0;return false}
  streak=(streak+1).coerceAtMost(limit)
  if(streak<limit)return false
  val last=runCatching{handshake()}.getOrDefault(0L)
  // Clock jump, unmeasured handshake, or fresh rekey must not claim failure.
  if(last<=0L||last>wall||wall-last<staleMs)return false
  return true
 }
}
