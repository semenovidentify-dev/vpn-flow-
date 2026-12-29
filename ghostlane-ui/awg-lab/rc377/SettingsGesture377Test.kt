package org.olcbox.app.ui.activities
import kotlin.math.abs
fun main(){
 val home=SettingsGestureSnapshot377(true,false,false,false,false)
 val menu=SettingsGestureSnapshot377(true,true,false,true,false)
 val nested=SettingsGestureSnapshot377(true,true,false,false,false)
 val moving=SettingsGestureSnapshot377(true,true,true,true,true)
 val dialog=SettingsGestureSnapshot377(true,true,true,false,false)
 check(home.canOpen&&!home.canClose && menu.canClose&&!menu.canOpen)
 check(!nested.canOpen&&!nested.canClose && moving.canOpen&&moving.canClose)
 check(!dialog.canOpen&&!dialog.canClose)
 val bounds=SettingsOpenGesture369.safeRootBounds(SettingsOpenGesture369.Bounds(0f,0f,1080f,2340f),70f,70f,90f,80f,63f,21f)
 check(!SettingsOpenGesture369.eligible(true,80f,1000f,bounds))
 check(!SettingsOpenGesture369.eligible(true,1010f,1000f,bounds))
 check(!SettingsOpenGesture369.eligible(true,540f,2300f,bounds))
 check(SettingsOpenGesture369.eligible(true,540f,1990f,bounds)) // low CTA
 check(SettingsOpenGesture369.eligible(true,540f,2100f,bounds)) // status/glass
 val slop=8f
 fun i(x:Float,y:Float,s:SettingsGestureSnapshot377)=settingsIntent377(x,y,slop,s.canOpen,s.canClose)
 check(i(-2f,3f,home)==SettingsGestureIntent377.Wait)
 check(i(-9f,8.5f,home)==SettingsGestureIntent377.Wait) // small diagonal jitter
 check(i(-22f,12f,home)==SettingsGestureIntent377.Open)
 check(i(30f,4f,home)==SettingsGestureIntent377.Reject)
 check(i(-4f,20f,home)==SettingsGestureIntent377.Reject)
 check(i(30f,4f,menu)==SettingsGestureIntent377.Close)
 check(i(35f,4f,nested)==SettingsGestureIntent377.Reject)
 check(i(-35f,4f,moving)==SettingsGestureIntent377.Open && i(35f,4f,moving)==SettingsGestureIntent377.Close)
 check(settingsChildVerticalClaim377(-9f,9f,-2f,7f,true))
 check(!settingsChildVerticalClaim377(-12f,9f,-8f,2f,true)) // CTA anti-tap guard
 check(!settingsChildVerticalClaim377(-9f,9f,-2f,7f,false))
 fun commit(travel:Float,peak:Float=travel,v:Float=0f,time:Long=400,samples:Int=6,cancel:Boolean=false,width:Float=412f):Boolean =
    settingsCommit377(settingsDragProgress377(travel,8f,width),travel,peak,v,time,samples,cancel)
 check(!commit(22f)) // previous tiny CTA pull remains cancelled
 check(commit(34f)) // deliberate slow short pull
 check(commit(24f,v=0f,time=42,samples=2)) // coalesced quick UP net velocity
 check(!commit(12f,v=1500f,time=20,samples=2)) // tap/jitter
 check(!commit(24f,peak=45f,v=0f,time=42,samples=2)) // fallback disabled on reversal
 check(!commit(38f,peak=55f,v=-700f,time=90,samples=5))
 check(commit(65f,peak=66f,v=-800f,time=180,samples=8)) // tiny UP jitter not veto
 check(!commit(200f,cancel=true))
 // Every takeover starts from the currently displayed fraction, no reset.
 var count=0
 for(hidden in (0..100).map{it/100f})for(open in listOf(false,true))for(width in listOf(320f,412f,720f,1080f)) {
     val anchor=20f
     val p0=settingsDragProgress377(anchor,anchor,width)
     check(settingsHidden377(hidden,open,p0)==hidden)
     for(travel in listOf(0f,20f,40f,80f,160f,480f)){
         val p=settingsDragProgress377(travel,anchor,width)
         val shown=settingsHidden377(hidden,open,p)
         check(shown in 0f..1f && (if(open)shown<=hidden+.001f else shown>=hidden-.001f))
         check(settingsHidden377(hidden,open,settingsDragProgress377(anchor,anchor,width))==hidden)
         count++
     }
 }
 // Actual helpers replay the complete decision path for a simple trace.
 data class Point(val x:Float,val y:Float,val ms:Long)
 data class Result(val qualified:Boolean,val target:Boolean,val firstHidden:Float)
 fun replay(points:List<Point>,snapshot:SettingsGestureSnapshot377,hidden:Float,fallback:Boolean,
            velocity:Float=0f,cancel:Boolean=false,childClaim:Boolean=false):Result {
     var pull:SettingsPullStart377?=null
     var opening=false;var peak=0f;var travel=0f;var progress=0f;var first=hidden
     for((index,point) in points.withIndex()){
         if(pull==null){
             when(settingsIntent377(point.x,point.y,slop,snapshot.canOpen,snapshot.canClose)){
                 SettingsGestureIntent377.Reject->return Result(false,fallback,hidden)
                 SettingsGestureIntent377.Wait->{
                     if(childClaim&&index==0&&settingsChildVerticalClaim377(point.x,point.y,point.x,point.y,true))
                         return Result(false,fallback,hidden)
                     continue
                 }
                 SettingsGestureIntent377.Open->opening=true
                 SettingsGestureIntent377.Close->opening=false
             }
             travel=if(opening)-point.x else point.x
             pull=SettingsPullStart377(hidden,fallback,if(snapshot.moving)travel else slop)
             first=settingsHidden377(hidden,opening,settingsDragProgress377(travel,pull.anchorPx,412f))
         }
         val start=checkNotNull(pull)
         travel=if(opening)-point.x else point.x;peak=maxOf(peak,travel)
         progress=settingsDragProgress377(travel,start.anchorPx,412f)
     }
     if(pull==null)return Result(false,fallback,hidden)
     val accepted=settingsCommit377(progress,travel,peak,velocity,points.last().ms,points.size+1,cancel)
     return Result(true,if(accepted)opening else pull.fallbackOpen,first)
 }
 check(replay(listOf(Point(-24f,3f,42)),home,1f,false).target)
 check(replay(listOf(Point(-9f,8.5f,40),Point(-18f,9f,90),Point(-34f,10f,320)),home,1f,false).target)
 check(!replay(listOf(Point(-18f,3f,130),Point(-22f,4f,400)),home,1f,false).target)
 check(!replay(listOf(Point(-60f,3f,110),Point(-20f,3f,170)),home,1f,false,-600f).target)
 check(!replay(listOf(Point(-4f,10f,50),Point(-70f,20f,200)),home,1f,false,childClaim=true).qualified)
 val reverse=replay(listOf(Point(14f,3f,40),Point(40f,4f,160)),moving,.42f,true)
 check(reverse.qualified&&!reverse.target&&reverse.firstHidden==.42f)
 val retry=replay(listOf(Point(-14f,3f,50),Point(-42f,4f,180)),moving,.42f,false)
 check(retry.qualified&&retry.target&&retry.firstHidden==.42f)
 val cancelled=replay(listOf(Point(14f,3f,40),Point(45f,4f,180)),moving,.42f,true,cancel=true)
 check(cancelled.qualified&&cancelled.target&&cancelled.firstHidden==.42f)
 check(!replay(listOf(Point(50f,3f,100)),dialog,.42f,true).qualified)
 // Fallback target survives a short/cancelled interruption, not direction guess.
 val takeover=SettingsPullStart377(.42f,true,20f)
 check(takeover.fallbackOpen)
 check(!commit(20f,cancel=true))
 println("RC7_GESTURE_TRACE_FAST_SLOW_TAKEOVER_REVERSAL_VERTICAL_SYSTEM_CTA_PASS $count")
}
