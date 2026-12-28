package org.olcbox.app.vpn.service.engine
/** Direct native TUN is an exact capability subset, not a rewritten policy. */
internal object AwgDirectPolicy366 {
 fun reason(api:Int,global:Boolean,requiresRules:Boolean,youtube:Boolean,killSwitch:Boolean):String?=when{
  api<29->"android_api"
  !global->"routing_mode"
  requiresRules->"custom_routing_rules"
  youtube->"youtube_enabled"
  killSwitch->"kill_switch"
  else->null
 }
 fun eligible(api:Int,global:Boolean,requiresRules:Boolean,youtube:Boolean,killSwitch:Boolean):Boolean=
  reason(api,global,requiresRules,youtube,killSwitch)==null
}
