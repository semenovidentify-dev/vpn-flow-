package org.olcbox.app.vpn.service.engine
fun main(){
 val start=1_000_000L
 val a=AwgDirectStall367()
 var calls=0
 fun step(i:Int,tx:Long,rx:Long,handshake:Long=start-250_000L)=a.observe(tx,rx,15_000L*i,start+15_000L*i){calls++;handshake}
 check(!step(0,0,0))
 check(!step(1,0,0));check(!step(2,0,0));check(calls==0) // idle
 check(!step(3,10,0));check(!step(4,20,0));check(!step(5,30,0,start+15_000L*5-5))
 check(calls==1) // fresh handshake despite upload
 check(!step(6,40,1));check(!step(7,50,1));check(!step(8,60,1));check(step(9,70,1))
 check(!step(10,0,0)) // counters reset
 val clock=AwgDirectStall367()
 check(!clock.observe(0,0,0,start){0})
 check(!clock.observe(1,0,15_000,start+500_000){start-250_000})
 check(!clock.observe(2,0,30_000,start+515_000){start-250_000})
 check(!clock.observe(3,0,45_000,start+530_000){start-250_000})
 check(!clock.observe(4,0,60_000,start+545_000){start+999_999})
 println("AWG_DIRECT_STALL_IDLE_REKEY_CLOCK_RESET_AND_RECOVERY_MATRIX_PASS")
}
