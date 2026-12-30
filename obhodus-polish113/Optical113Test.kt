package org.olcbox.app.ui.features.home
fun main(){
 val p=RippleIndex111;var count=0
 fun c(ok:Boolean){check(ok);count++}
 for(original in listOf(false,true)){
  for(id in 0 until p.COUNT){val path=p.path(id);c(cinematicPath113(path,original)==(if(original)"original/"+path else path))}
  c(cinematicPath113(p.path(p.ON),original)=="static/on.webp")
  c(cinematicPath113(p.path(p.OFF),original)=="static/off.webp")
 }
 for(expected in listOf("Start","Stop","Cancel"))for(requested in listOf("Start","Stop","Cancel",null))for(age in listOf(-1L,0L,2000L,2001L))c(cinematicIntent113(expected,requested,age)==(requested==expected&&age in 0L..2000L))
 for(t in 0L..42L)c(p.returnOff(t)==if(t>=42L)p.OFF else p.position(41L-t,0,true,false))
 for(heldOriginal in listOf(false,true))for(original in listOf(false,true))for(id in 0 until p.COUNT){
  val held=(id+5)%p.COUNT;val next=(id+11)%p.COUNT;val branch=(id+17)%p.COUNT
  val want=cinematicWants113(held,heldOriginal,id,next,branch,original)
  val expected=listOf(cinematicPath113(p.path(held),heldOriginal),cinematicPath113(p.path(id),original),cinematicPath113(p.path(branch),original),cinematicPath113(p.path(next),original)).distinct().take(3)
  c(want==expected&&want.size<=3&&want.first()==cinematicPath113(p.path(held),heldOriginal))
 }
 println("OBHODUS113_CTA_MODALITY_AND_SHARED_CACHE_PASS "+count)
}
