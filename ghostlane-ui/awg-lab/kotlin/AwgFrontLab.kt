// SPDX-License-Identifier: Apache-2.0
package org.olcbox.app.net.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.olcbox.app.net.Routing
import org.olcbox.app.net.SocksLogin
import org.olcbox.app.net.XrayGeodata

/**
 * Experimental adapter for a verified authenticated AWG netstack SOCKS port.
 * Reuses the exact same common routing, geo and DNS writers as the room front,
 * preserving custom rule priority and the default tunneled outbound.
 * No packet is classified independently by the AWG bridge.
 * No Android wiring yet; this is a source-level architectural proof.
 */
internal object AwgFrontLab {
 fun build(
  plan: CoreInbound.Plan,
  awgLogin: SocksLogin,
  awgPort: Int,
  routing: Routing,
  geodata: XrayGeodata.Lists? = null,
  refilterDat: Boolean = false
 ): String {
  require(awgPort in 1024..65535 && awgPort != plan.own.port && awgPort != plan.lan?.port)
  val rtcFront = Json.parseToJsonElement(CoreRoomFront.build(
   plan=plan,roomLogin=awgLogin,routing=routing,geodata=geodata,refilterDat=refilterDat
  )).jsonObject
  val outbounds=rtcFront.getValue("outbounds").jsonArray
  check(outbounds.isNotEmpty())
  val front=outbounds.first().jsonObject
  check(front.getValue("tag")==JsonPrimitive(CoreRoomFront.ROOM))
  check(front.getValue("protocol")==JsonPrimitive("socks"))
  check(outbounds.count { it.jsonObject["tag"]==JsonPrimitive(CoreRoomFront.ROOM) }==1)
  val old=front.getValue("settings").jsonObject
  check(old.getValue("address")==JsonPrimitive(CoreInbound.LOOPBACK))
  check(old.getValue("port").jsonPrimitive.int==1080)
  val changed=JsonObject(front+("settings" to JsonObject(old+("port" to JsonPrimitive(awgPort)))))
  return JsonObject(rtcFront+("outbounds" to JsonArray(listOf(changed)+outbounds.drop(1)))).toString()
 }
}
