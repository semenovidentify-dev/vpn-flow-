package org.olcbox.app.net.core
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import org.olcbox.app.net.CustomRules
import org.olcbox.app.net.DirectDns
import org.olcbox.app.net.Routing
import org.olcbox.app.net.SocksLogin
import org.olcbox.app.net.XrayGeodata
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue
class AwgFrontLabTest {
 private val plan=CoreInbound.Plan(CoreInbound.Tunnel(30100,SocksLogin("fixture","fixture-secret")))
 private val auth=SocksLogin("awg-fixture","random-fixture-only")
 private val resolver=DirectDns.Servers(listOf("192.0.2.53"))
 private val lists=XrayGeodata.Lists(listOf("domain:ru","domain:shop.example"),listOf("198.51.100.0/24"))
 @Test fun exactExistingRoutingAndDNSReused() {
  val rules=Routing.Rules("/unused",resolver,Routing.Policy.Bypass("ru"),CustomRules.of(
    listOf("direct.example","192.0.2.0/24","conflict.example"),
    listOf("conflict.example","protected.example")))
  for(routing in listOf(Routing.Global,rules,Routing.BypassRussia("/unused",resolver))){
   val geo=if(routing is Routing.RuleBased)lists else null
   val base=Json.parseToJsonElement(CoreRoomFront.build(plan,auth,routing,geo)).jsonObject
   val awg=Json.parseToJsonElement(AwgFrontLab.build(plan,auth,30101,routing,geo)).jsonObject
   assertEquals(base-"outbounds",awg-"outbounds")
   val baseOut=base.getValue("outbounds").jsonArray
   val awgOut=awg.getValue("outbounds").jsonArray
   assertEquals(baseOut.drop(1),awgOut.drop(1))
   val expected=baseOut.first().jsonObject
   val actual=awgOut.first().jsonObject
   assertEquals(expected-"settings",actual-"settings")
   assertEquals(expected.getValue("settings").jsonObject+("port" to JsonPrimitive(30101)),actual.getValue("settings").jsonObject)
   if(routing is Routing.RuleBased) {
    val cfg=awg.toString()
    assertTrue("conflict.example" in cfg || routing is Routing.BypassRussia)
    assertTrue("direct" in cfg && "room" in cfg)
    assertTrue("192.0.2.53" in cfg)
   }
  }
 }
 @Test fun requireExplicitMatchedLoopbackPort() {
  assertFailsWith<IllegalArgumentException>{AwgFrontLab.build(plan,auth,30100,Routing.Global)}
  assertFailsWith<IllegalArgumentException>{AwgFrontLab.build(plan,auth,0,Routing.Global)}
 }
}
