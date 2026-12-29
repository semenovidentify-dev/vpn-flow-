package org.olcbox.app.vpn.service.engine
import org.olcbox.app.ui.features.home.*

fun main(){
 var checks=0
 fun expect(p:TilePresentation107,state:TileState107,status:String,route:AdaptiveRoute369?){
  check(p.state==state&&p.status==status&&p.route==route){p.toString()}
  check(p.clickable==(state!=TileState107.Unavailable));checks++
 }
 for(route in listOf(AdaptiveRoute369.Lte,AdaptiveRoute369.Wifi)){
  val other=if(route==AdaptiveRoute369.Lte)AdaptiveRoute369.Wifi else AdaptiveRoute369.Lte
  val off=AdaptiveChoice369(route,AdaptiveAction369.Start)
  val pending=AdaptiveChoice369(route,AdaptiveAction369.Cancel)
  val active=AdaptiveChoice369(route,AdaptiveAction369.Stop,active=true)
  val failed=AdaptiveChoice369(route,AdaptiveAction369.Stop,failed=true)
  val request=StartDispatch107(1,route,4000);val stop=StopDispatch107(route,4000)
  fun p(c:AdaptiveChoice369,g:ObhodusPhase=ObhodusPhase.Disconnected,s:StartDispatch107?=null,t:StopDispatch107?=null,n:Long=0,m:Boolean=false)=tilePresentation107(c,g,m,s,t,n)
  expect(p(off),TileState107.Inactive,"Выключено",route)
  expect(p(off,s=request),TileState107.Unavailable,"Подключение…",route)
  expect(p(off.copy(route=other),s=request),TileState107.Unavailable,"Подключение…",route)
  expect(p(off,s=request,n=3999),TileState107.Unavailable,"Подключение…",route)
  expect(p(off,s=request,n=4000),TileState107.Inactive,"Выключено",route)
  expect(p(off,s=null),TileState107.Inactive,"Выключено",route) // rejected/released
  expect(p(pending,ObhodusPhase.Connecting,n=20_000),TileState107.Unavailable,"Подключение…",route)
  expect(p(pending,ObhodusPhase.Reconnecting,n=20_000),TileState107.Unavailable,"Переподключение…",route)
  expect(p(active,ObhodusPhase.Connected,s=request),TileState107.Active,"Подключено",route)
  expect(p(active,ObhodusPhase.Connected,t=stop),TileState107.Unavailable,"Отключение…",route)
  expect(p(pending,ObhodusPhase.Connecting,t=stop),TileState107.Unavailable,"Отключение…",route)
  expect(p(active,ObhodusPhase.Connected,t=stop,n=4000),TileState107.Active,"Подключено",route)
  expect(p(AdaptiveChoice369(route,AdaptiveAction369.Wait),ObhodusPhase.Stopping,n=20_000),TileState107.Unavailable,"Отключение…",route)
  expect(p(off,t=stop),TileState107.Inactive,"Выключено",route)
  expect(p(off.copy(failed=true),ObhodusPhase.Failed,s=request.copy(retryFromFailure=true)),TileState107.Unavailable,"Подключение…",route)
  expect(p(off.copy(failed=true),ObhodusPhase.Failed,s=null),TileState107.Inactive,"Ошибка",route)
  expect(p(failed,ObhodusPhase.Failed,s=request),TileState107.Inactive,"Ошибка",route)
  expect(p(failed,ObhodusPhase.Failed,t=stop),TileState107.Unavailable,"Отключение…",route)
  expect(p(AdaptiveChoice369(null,AdaptiveAction369.NoNetwork),s=request),TileState107.Unavailable,"Нет сети",null)
  expect(p(off.copy(action=AdaptiveAction369.Configure)),TileState107.Inactive,"Добавьте ключ",route)
  expect(p(off.copy(action=AdaptiveAction369.Wait)),TileState107.Unavailable,"Ожидание",route)
  expect(p(active,ObhodusPhase.Connected,m=true),TileState107.Unavailable,"Управляется системой",route)
  check(!adaptiveTap369(off,off.copy(route=other)));checks++
  check(!adaptiveTap369(off,pending));checks++
  check(!p(off,s=request).clickable&&!p(pending,ObhodusPhase.Connecting).clickable&&!p(active,ObhodusPhase.Connected,t=stop).clickable);checks++
  // Shade re-opening uses the same process receipt/real owner, not old tile state.
  expect(p(off,s=request,n=800),TileState107.Unavailable,"Подключение…",route)
  for(n in listOf(0L,50L,1000L,3999L,4000L,100_000L)){
   expect(p(pending,ObhodusPhase.Connecting,s=request,n=n),TileState107.Unavailable,"Подключение…",route)
   expect(p(active,ObhodusPhase.Connected,s=request,n=n),TileState107.Active,"Подключено",route)
   expect(p(AdaptiveChoice369(route,AdaptiveAction369.Wait),ObhodusPhase.Stopping,t=stop,n=n),TileState107.Unavailable,"Отключение…",route)
  }
 }
 check(checks==88){checks}
 println("OBHODUS107_QS_LTE_WIFI_ACCEPTED_PENDING_TERMINAL_LIFECYCLE_MATRIX_PASS $checks")
}
