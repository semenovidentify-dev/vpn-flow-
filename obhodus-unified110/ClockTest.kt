package org.olcbox.app.ui.features.home
fun main(){
 fun vec(t:Float):FloatArray{
  val p=sample110(t)
  val result=FloatArray(17)
  result[(p.center+16)%17]=p.before
  result[p.center]=1f-p.before-p.after
  result[(p.center+1)%17]=p.after
  check(result.all{it>=0f} && kotlin.math.abs(result.sum()-1)<0.00001f)
  return result
 }
 repeat(15001){vec(it.toFloat())}
 for(i in 0..16){
  val a=vec(Cycle110-0.1f)[i]; val b=vec(Cycle110)[i]; val c=vec(Cycle110+0.1f)[i]
  check(kotlin.math.abs(a+c-2f*b)<0.0003f)
  check(b==vec(0f)[i])
 }
 println("PERIODIC_VALUE_AND_VELOCITY_110_PASS")
}