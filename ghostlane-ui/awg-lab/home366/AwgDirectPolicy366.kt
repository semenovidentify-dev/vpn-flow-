package org.olcbox.app.vpn.service.engine
/** Direct native TUN is an exact capability subset, not a rewritten policy. */
internal object AwgDirectPolicy366 {
 fun eligible(api:Int,global:Boolean,requiresRules:Boolean,youtube:Boolean,killSwitch:Boolean):Boolean=
  api>=29&&global&&!requiresRules&&!youtube&&!killSwitch
}
