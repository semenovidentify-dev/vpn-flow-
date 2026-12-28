package org.olcbox.app.awglab

// Pure Android interaction policy, intentionally no service/manifest wiring
// until real one-TUN engine integration passes. No UI may display Active
// solely because a preference is enabled.
internal enum class Physical { None, LTE, Wifi }
internal enum class Owner { None, RTC, AWG, YoutubeLocal, Foreign }
internal enum class Phase { Idle, Starting, Ready, Stopping, Failed }
internal enum class Tile { LTE, Wifi }
internal enum class Presentation { Inactive, Active, Loading, Unavailable }
internal enum class Tap { NoAction, RequestRtc, RequestAwg, Stop }

internal data class Snapshot(
 val physical: Physical,
 val owner: Owner,
 val phase: Phase,
 val requested: Owner = Owner.None,
 val rtcConfigured: Boolean = false,
 val awgConfigured: Boolean = false,
 val generation: Long = 0
)
internal object TransportTilePolicy {
 fun engine(t: Tile) = if (t==Tile.LTE) Owner.RTC else Owner.AWG
 private fun available(t: Tile, s: Snapshot) =
  s.owner!=Owner.Foreign &&
  if (t==Tile.LTE) s.physical==Physical.LTE&&s.rtcConfigured
  else s.physical==Physical.Wifi&&s.awgConfigured
 fun presentation(t:Tile,s:Snapshot):Presentation {
  val target=engine(t)
  if (s.owner==target && s.phase==Phase.Ready) return Presentation.Active
  if ((s.phase==Phase.Starting||s.phase==Phase.Stopping) &&
    (s.owner==target||s.requested==target)) return Presentation.Loading
  return if(available(t,s)&&s.phase!=Phase.Starting&&s.phase!=Phase.Stopping)
   Presentation.Inactive else Presentation.Unavailable
 }
 fun tap(t:Tile,s:Snapshot):Tap=when(presentation(t,s)){
  Presentation.Active -> Tap.Stop
  Presentation.Inactive -> if(t==Tile.LTE) Tap.RequestRtc else Tap.RequestAwg
  else -> Tap.NoAction
 }
}
