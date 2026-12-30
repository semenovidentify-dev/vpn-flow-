package org.olcbox.app.ui.features.home
fun main(){
 var n=0;var prior=1f
 for(i in -100..1100){val x=i/1000f;val a=returnAlpha117(x);check(a in 0f..1f && a<=prior+0.000001f);prior=a;n++}
 for(x in listOf(-1f,0f,.5f,1f,2f)){val expected=when{x<=0f->1f;x>=1f->0f;else->.5f};check(returnAlpha117(x)==expected);n++}
 for(off in listOf(false,true))for(original in listOf(false,true))for(fallback in listOf(false,true)){
  val expected=!original&&(off||fallback);check(showIndependentOrb117(off,original,fallback)==expected);n++
 }
 println("OBHODUS117_FINITE_NEUTRAL_BUTTON_RETURN_PASS $n")
}
