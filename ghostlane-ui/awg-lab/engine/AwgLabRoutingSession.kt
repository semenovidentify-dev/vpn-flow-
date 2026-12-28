// SPDX-License-Identifier: Apache-2.0
package org.olcbox.app.vpn.service.engine

import android.net.Network
import android.net.VpnService
import android.os.ParcelFileDescriptor
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import org.olcbox.app.net.IosCore
import org.olcbox.app.net.Routing
import org.olcbox.app.net.SocksLogin
import org.olcbox.app.net.TunnelVerifier
import org.olcbox.app.net.XrayGeodata
import org.olcbox.app.net.core.AwgFrontLab
import org.olcbox.app.net.core.CoreInbound
import org.olcbox.app.vpn.AndroidConnectionMode
import org.olcbox.app.vpn.service.RustCore
import org.olcbox.app.vpn.service.RustCoreBackend
import org.olcbox.app.vpn.service.engine.RustGeodataBackend
import java.security.SecureRandom
import kotlin.coroutines.coroutineContext

/**
 * One AWG session behind the same service-owned HEV/TUN + Rust routing
 * configuration as RTC. No standalone VPN service or TUN. Caller MUST hold
 * the service lifecycle lock, stop and join previous RTC/YouTube/bridge and
 * prove the current-generation upstream before invoking start.
 *
 * The shared local SOCKS endpoint must not alone admit Connected. Use
 * [receivedBytes] plus the service's current authenticated-path exit proof.
 */
internal class AwgLabRoutingSession(private val host:EngineHost) {
 private val lock=Any()
 private var native:AwgLabHandle?=null
 private var coreOwned=false
 private var directOwned=false
 private var awgLoginActive:SocksLogin?=null
 private val random=SecureRandom()
 private fun randomSecret()=ByteArray(24).also(random::nextBytes).joinToString(""){"%02x".format(it.toInt() and 255)}
 data class ForceEndpoint(val port:Int,val login:SocksLogin)
 fun forceEndpoint():ForceEndpoint?=synchronized(lock){val n=native;val l=awgLoginActive;if(n!=null&&l!=null&&coreOwned)ForceEndpoint(n.port,l)else null}
 fun receivedBytes():Long=synchronized(lock){native?.receivedBytes() ?: 0L}
 fun runtimeMetrics367():LongArray?=synchronized(lock){native?.runtimeMetrics367()}
 fun sentBytes():Long=synchronized(lock){if(directOwned)native?.sentBytes() ?: 0L else 0L}
 fun handshakeMillis():Long=synchronized(lock){if(directOwned)native?.handshakeMillis() ?: 0L else 0L}
 fun isDirect():Boolean=synchronized(lock){directOwned&&native!=null}
 fun isRunning():Boolean=synchronized(lock){val n=native; n!=null&&(if(directOwned)n.isRunning() else coreOwned&&RustCore.backend?.isCoreRunning()==true)}
 suspend fun prepareDirect(upstream:Network,isCurrent:()->Boolean):AwgDirectPreparation367=withContext(Dispatchers.IO){
  val service=host.context as? VpnService ?:return@withContext AwgDirectPreparation367(null,"service_unavailable")
  if(!isCurrent())return@withContext AwgDirectPreparation367(null,"owner_retired")
  AwgLabBackendAccess.backend?.prepareDirect(service,upstream,isCurrent)?:AwgDirectPreparation367(null,"backend_unavailable")
 }
 suspend fun startDirect(prepared:AwgDirectPrepared366,upstream:Network,tun:ParcelFileDescriptor,isCurrent:()->Boolean):Boolean=try{
  val service=host.context as VpnService
  withContext(Dispatchers.IO){synchronized(lock){
   check(native==null&&!coreOwned&&!directOwned&&isCurrent())
   val h=checkNotNull(prepared.start(service,upstream,tun,isCurrent))
   native=h;directOwned=true
   check(isCurrent()&&h.isRunning())
  }}
  coroutineContext.ensureActive();check(isCurrent());true
 }catch(e:CancellationException){withContext(NonCancellable+Dispatchers.IO){stop()};throw e}
  catch(_:Exception){withContext(NonCancellable+Dispatchers.IO){stop()};false}

 /** No secret, endpoint, or third-party configuration appears in error logs. */
 suspend fun start(upstream:Network,expectedGeneration:Long,isCurrent:()->Boolean,
   prepareBlockedOnlyDir:suspend (RustCoreBackend)->String):Boolean{
  val backend=RustCore.backend ?:return false
  val awg=AwgLabBackendAccess.backend ?:return false
  val service=host.context as? VpnService ?:return false
  if(host.connectionMode!=AndroidConnectionMode.Tun||!isCurrent()||host.generation!=expectedGeneration)return false
  val routing=IosCore.effective(host.routingFor(upstream))
  val rules=routing as? Routing.RuleBased
  val geodata=(rules?.policy as? Routing.Policy.Bypass)?.let{XrayGeodata.lists(it.region)}
  val blockedDir=if(rules?.policy==Routing.Policy.BlockedOnly)prepareBlockedOnlyDir(backend) else null
  return try {
   val port=host.sessionCorePort.acquire()
   val login=checkNotNull(SocksLogin.of(host.socksUsername,host.socksPassword))
   val awgLogin=checkNotNull(SocksLogin.of(randomSecret(),randomSecret()))
   coroutineContext.ensureActive()
   host.waitForSocksPortReleased(port,host.socksReleaseQuickTimeoutMs)
   withContext(Dispatchers.IO){
    synchronized(lock){
     check(native==null&&!coreOwned&&!directOwned)
     check(isCurrent())
     backend.load()
     check(!backend.isOlcRunning()&&!backend.isCoreRunning())
     val h=checkNotNull(awg.start(service,upstream,awgLogin.username,awgLogin.password,isCurrent))
     native=h
     awgLoginActive=awgLogin
     check(isCurrent())
     val json=AwgFrontLab.build(CoreInbound.Plan(CoreInbound.Tunnel(port,login)),awgLogin,h.port,
       routing,geodata,refilterDat=blockedDir!=null)
     val protect:(Int)->Boolean={fd->isCurrent()&&host.protect(fd)}
     val log:(Int,String)->Unit={level,_->if(level<=2)host.addLog("AWG routing engine warning")}
     // Mark ownership before native call: a thrown partial start must still be stopped.
     coreOwned=true
     if(blockedDir!=null)(backend as RustGeodataBackend).startCoreWithGeodata(json,blockedDir,protect,log)
     else backend.startCore(json,protect,log)
     check(isCurrent()&&backend.isCoreRunning())
    }
   }
   coroutineContext.ensureActive()
   if(!isCurrent())error("retired AWG request")
   host.activeCorePort=port;host.activeCoreLogin=login
   check(host.waitForSocksPortOpen(port,host.coreReadyTimeoutMs)&&isRunning()&&isCurrent())
   host.addLog("AWG routing front ready; transport not yet verified")
   true
  }catch(e:CancellationException){
   withContext(NonCancellable+Dispatchers.IO){stop()}
   throw e
  }catch(_:Exception){
   host.addLog("AWG transport start failed")
   withContext(NonCancellable+Dispatchers.IO){stop()}
   false
  }
 }
 /** Verify a real internet response through the actual native AWG SOCKS
  * listener; the Rust front's exit may legitimately be Russia-direct. This
  * is one bounded startup probe only, never a polling or background loop. */
 suspend fun proveRemotePayload(isCurrent:()->Boolean):Boolean {
  val session=synchronized(lock){val n=native;val l=awgLoginActive;if(n!=null&&l!=null)n to l else null}?:return false
  if(!isCurrent())return false
  val before=session.first.receivedBytes()
  val exit=TunnelVerifier.verify(startupHedge=true,socksHost="127.0.0.1",socksPort=session.first.port,
      username=session.second.username,password=session.second.password)
  return exit!=null&&isCurrent()&&synchronized(lock){
      native===session.first&&awgLoginActive===session.second&&session.first.receivedBytes()>before
  }
 }
 /** Must be called off the main thread; never overlap previous stop/start. */
 fun stop()=synchronized(lock){
  if(coreOwned){runCatching{RustCore.backend?.stopCore()};coreOwned=false}
  native?.let{h->runCatching{h.close()}};native=null;awgLoginActive=null;directOwned=false
  host.activeCorePort=null;host.activeCoreLogin=null;host.sessionCorePort.release()
 }
}
