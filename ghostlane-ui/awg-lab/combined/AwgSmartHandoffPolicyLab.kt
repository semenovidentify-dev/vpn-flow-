package org.olcbox.app.vpn.service.engine
/** Pure permission matrix: never start AWG here; only honor existing
 * LTE-only opt-in while the current service still owns its TUN. */
internal object AwgSmartHandoffPolicyLab {
 fun maySwitchToRtc(armed:Boolean,requested:Boolean,ownTun:Boolean,currentGeneration:Boolean,
  cellular:Boolean,validated:Boolean,rtcProfile:Boolean)=
   armed&&requested&&ownTun&&currentGeneration&&cellular&&validated&&rtcProfile
}
