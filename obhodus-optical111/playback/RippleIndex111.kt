package org.olcbox.app.ui.features.home
internal object RippleIndex111 {
 const val OFF=-1; const val ON=-2; const val ENTER=12; const val WAIT=150; const val STEP=6; const val FORK=18; const val TAIL=24; const val CANCEL=12
 private const val FIN=ENTER+WAIT; private const val END=FIN+27*FORK; private const val ERR=END+TAIL; const val COUNT=ERR+26*CANCEL
 fun tick(ns:Long):Long {val x=ns.coerceAtLeast(0);return x/1_000_000_000L*30+(x%1_000_000_000L)*30/1_000_000_000L}
 fun gate(ns:Long):Long {val x=ns.coerceAtLeast(0);return (x/200_000_000L+if(x%200_000_000L==0L)0 else 1)*STEP}
 fun waiting(t:Long):Int=if(t<ENTER)t.coerceAtLeast(0).toInt() else ENTER+((t-ENTER)%WAIT).toInt()
 fun position(t:Long,b:Long,proof:Boolean,cancel:Boolean):Int {
  if(b<0||t<b)return waiting(t);check(b%STEP==0L);val i=t-b;val key=waiting(b)/STEP
  if(cancel)return if(i>=CANCEL||key==0)OFF else ERR+(key-1)*CANCEL+i.toInt()
  if(!proof)return waiting(t)
  return if(i<FORK)FIN+key*FORK+i.toInt() else if(i<FORK+TAIL)END+i.toInt()-FORK else ON
 }
 fun returnOff(age:Long):Int=if(age>=FORK+TAIL)OFF else position(FORK+TAIL-1-age.coerceAtLeast(0),0,true,false)
 private fun local(id:Int):Int {check(id in 0 until COUNT);return when {id<ENTER->id;id<FIN->id-ENTER;id<END->(id-FIN)%FORK;id<ERR->id-END;else->(id-ERR)%CANCEL}}
 fun left(id:Int)=2+(local(id) and 1)*644
 fun top(id:Int)=2+((local(id) shr 1) and 1)*962
 private fun num(n:Int)=n.toString().padStart(3,'0')
 fun path(id:Int):String=if(id==OFF)"static/off.webp" else if(id==ON)"static/on.webp" else {
  val p="-"+num(local(id)/4)+".webp"
  when{ id<ENTER->"pages/enter$p";id<FIN->"pages/wait$p";id<END->"pages/finish-${num((id-FIN)/FORK*STEP)}$p";id<ERR->"pages/tail$p";else->"pages/cancel-${num(((id-ERR)/CANCEL+1)*STEP)}$p" }
 }
 fun wants(held:Int, current:Int, next:Int?, branch:Int?):List<String> = listOfNotNull(held.takeIf{it>=0},current.takeIf{it>=0},branch?.takeIf{it>=0},next?.takeIf{it>=0}).map(::path).distinct().take(3)
}
