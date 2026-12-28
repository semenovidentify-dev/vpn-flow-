package org.olcbox.app.awglab
fun main(){
 val down=Snapshot(Physical.Wifi,Owner.None,Phase.Idle,rtcConfigured=true,awgConfigured=true)
 check(TransportTilePolicy.tap(Tile.Wifi,down)==Tap.RequestAwg)
 check(TransportTilePolicy.tap(Tile.LTE,down)==Tap.NoAction)
 check(TransportTilePolicy.tap(Tile.Wifi,down.copy(awgConfigured=false))==Tap.NoAction)
 check(TransportTilePolicy.tap(Tile.Wifi,down.copy(owner=Owner.Foreign))==Tap.NoAction)
 check(TransportTilePolicy.tap(Tile.Wifi,down.copy(owner=Owner.RTC,phase=Phase.Ready))==Tap.RequestAwg)
 val starting=down.copy(requested=Owner.AWG,phase=Phase.Starting)
 check(TransportTilePolicy.presentation(Tile.Wifi,starting)==Presentation.Loading)
 check(TransportTilePolicy.tap(Tile.Wifi,starting)==Tap.NoAction)
 check(TransportTilePolicy.tap(Tile.LTE,starting)==Tap.NoAction)
 val ready=down.copy(owner=Owner.AWG,phase=Phase.Ready)
 check(TransportTilePolicy.presentation(Tile.Wifi,ready)==Presentation.Active)
 check(TransportTilePolicy.tap(Tile.Wifi,ready)==Tap.Stop)
 check(TransportTilePolicy.tap(Tile.Wifi,ready.copy(physical=Physical.None))==Tap.Stop)
 for(n in Physical.values())for(o in Owner.values())for(p in Phase.values()){
  val s=Snapshot(n,o,p,rtcConfigured=true,awgConfigured=true)
  val a=TransportTilePolicy.presentation(Tile.LTE,s)
  val b=TransportTilePolicy.presentation(Tile.Wifi,s)
  check(a!=Presentation.Active||b!=Presentation.Active)
  if (o==Owner.Foreign) {
   check(TransportTilePolicy.tap(Tile.LTE,s)==Tap.NoAction)
   check(TransportTilePolicy.tap(Tile.Wifi,s)==Tap.NoAction)
  }
  if(n!=Physical.LTE)check(TransportTilePolicy.tap(Tile.LTE,s)!=Tap.RequestRtc)
  if(n!=Physical.Wifi)check(TransportTilePolicy.tap(Tile.Wifi,s)!=Tap.RequestAwg)
 }
 println("AWG_QS_POLICY_PASS")
}
