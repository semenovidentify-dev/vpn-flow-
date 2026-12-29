package org.olcbox.app.vpn.service.engine

import org.olcbox.app.ui.features.home.*

/** Only covers the dispatch gap; authoritative service phases have no UI timeout. */
internal const val TILE_DISPATCH_WINDOW_107=4_000L
internal data class StartDispatch107(val token:Long,val route:AdaptiveRoute369,val deadline:Long,val retryFromFailure:Boolean=false)
internal data class StopDispatch107(val route:AdaptiveRoute369?,val deadline:Long)
internal enum class TileState107 { Inactive, Active, Unavailable }
internal data class TilePresentation107(val route:AdaptiveRoute369?,val state:TileState107,val status:String) {
    val clickable:Boolean get()=state!=TileState107.Unavailable
    val subtitle:String get()=when(route){
        AdaptiveRoute369.Wifi->"Wi-Fi · $status"
        AdaptiveRoute369.Lte->"LTE · $status"
        else->status
    }
}
internal fun ownsAction107(choice:AdaptiveChoice369)=choice.action==AdaptiveAction369.Stop||choice.action==AdaptiveAction369.Cancel
internal fun stopDispatchCurrent107(stop:StopDispatch107?,choice:AdaptiveChoice369,phase:ObhodusPhase,now:Long)=
    stop!=null&&now<stop.deadline&&(ownsAction107(choice)||phase==ObhodusPhase.Stopping)

internal fun tilePresentation107(choice:AdaptiveChoice369,phase:ObhodusPhase,managed:Boolean,
    start:StartDispatch107?,stop:StopDispatch107?,now:Long):TilePresentation107 {
    fun pending(route:AdaptiveRoute369?,text:String)=TilePresentation107(route,TileState107.Unavailable,text)
    if(managed)return pending(choice.route,"Управляется системой")
    if(phase==ObhodusPhase.Stopping||stopDispatchCurrent107(stop,choice,phase,now))
        return pending(stop?.route?:choice.route,"Отключение…")
    if(choice.active&&phase==ObhodusPhase.Connected)
        return TilePresentation107(choice.route,TileState107.Active,"Подключено")
    // A previous terminal error may still be visible during an accepted retry.
    if(start?.retryFromFailure==true&&now<start.deadline&&phase==ObhodusPhase.Failed&&choice.action==AdaptiveAction369.Start)
        return pending(start.route,"Подключение…")
    if(choice.failed||phase==ObhodusPhase.Failed)
        return TilePresentation107(choice.route,if(choice.action==AdaptiveAction369.NoNetwork||choice.action==AdaptiveAction369.Wait)TileState107.Unavailable else TileState107.Inactive,"Ошибка")
    if(phase==ObhodusPhase.Reconnecting)return pending(choice.route,"Переподключение…")
    if(choice.action==AdaptiveAction369.Cancel||phase==ObhodusPhase.Connecting)
        return pending(if(choice.route==AdaptiveRoute369.Legacy)start?.route?:choice.route else choice.route?:start?.route,"Подключение…")
    if(start!=null&&now<start.deadline&&choice.action!=AdaptiveAction369.NoNetwork)
        return pending(start.route,"Подключение…")
    return when(choice.action){
        AdaptiveAction369.NoNetwork->pending(choice.route,"Нет сети")
        AdaptiveAction369.Wait->pending(choice.route,"Ожидание")
        AdaptiveAction369.Configure->TilePresentation107(choice.route,TileState107.Inactive,"Добавьте ключ")
        else->TilePresentation107(choice.route,TileState107.Inactive,"Выключено")
    }
}
