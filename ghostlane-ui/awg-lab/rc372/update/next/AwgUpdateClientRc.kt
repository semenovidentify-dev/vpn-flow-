// SPDX-License-Identifier: Apache-2.0
package org.olcbox.app.awgupdate

import android.content.Context
import android.content.Intent
import android.content.pm.PackageInfo
import android.content.pm.PackageManager
import android.net.Uri
import android.net.Network
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.InetSocketAddress
import java.net.Proxy
import org.olcbox.app.data.datasource.withProxyAuthentication
import org.olcbox.app.data.repository.SubscriptionFetchProxy
import org.olcbox.app.vpn.service.OlcboxVpnState
import java.net.URI
import java.net.URL
import java.security.MessageDigest
import java.security.cert.CertificateFactory
import java.security.cert.X509Certificate
import java.util.zip.ZipInputStream
import java.security.KeyStore
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.Cipher
import javax.crypto.spec.GCMParameterSpec
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import kotlin.coroutines.coroutineContext

/** No credentials, APK URL or signer supplied by a user can replace trust in the
 * certificate of this installed application. No native .so download or silent install. */
internal class AwgUpdateClientRc(context:Context){
 private val app=context.applicationContext
 private val pm=app.packageManager
 private val prefs=app.getSharedPreferences("awg-update-rc",Context.MODE_PRIVATE)
 private val dir=File(app.cacheDir,"updates")
 data class Release(val tag:String,val commit:String)
 data class VerifiedCatalog(val catalog:AwgCatalog,val uri:URI,val proxy:SubscriptionFetchProxy?,val network:Network?)
 data class VerifiedApk(val catalog:AwgCatalog,val file:File)
 data class PrivateCandidate(val catalog:AwgCatalog,val apkAssetId:Long,val proxy:SubscriptionFetchProxy?,val network:Network?)
 private val privateTokenFile=AtomicFile(File(app.noBackupFilesDir,"obhodus-update-source.enc"))
 private val tokenAlias="obhodus-awg-update-readonly-v1"
 private fun secretKey(create:Boolean):SecretKey?{
  val store=KeyStore.getInstance("AndroidKeyStore").apply{load(null)}
  (store.getKey(tokenAlias,null) as? SecretKey)?.let{return it}
  if(!create)return null
  return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore").run{
   init(KeyGenParameterSpec.Builder(tokenAlias,KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
    .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
   generateKey()
  }
 }
 private fun privateToken():String?=runCatching{
  if(!privateTokenFile.baseFile.isFile)return null
  val raw=privateTokenFile.readFully()
  try{
   require(raw.size in 48..512)
   val key=checkNotNull(secretKey(false));val iv=raw.copyOfRange(0,12)
   val cipher=Cipher.getInstance("AES/GCM/NoPadding")
   cipher.init(Cipher.DECRYPT_MODE,key,GCMParameterSpec(128,iv))
   val data=cipher.doFinal(raw,12,raw.size-12)
   try{data.toString(Charsets.US_ASCII).also{require(it.matches(Regex("github_pat_[A-Za-z0-9_]{40,255}")))}}finally{data.fill(0)}
  }finally{raw.fill(0)}
 }.getOrNull()
 suspend fun privateSourceConfigured():Boolean=withContext(Dispatchers.IO){privateToken()!=null}
 suspend fun savePrivateReadToken(value:String)=withContext(Dispatchers.IO){
  val clean=value.trim()
  if(clean.isEmpty()){privateTokenFile.delete();return@withContext}
  require(clean.matches(Regex("github_pat_[A-Za-z0-9_]{40,255}")))
  val data=clean.toByteArray(Charsets.US_ASCII)
  try{
   val cipher=Cipher.getInstance("AES/GCM/NoPadding")
   cipher.init(Cipher.ENCRYPT_MODE,checkNotNull(secretKey(true)))
   require(cipher.iv.size==12)
   val encrypted=cipher.iv+cipher.doFinal(data)
   val output=privateTokenFile.startWrite()
   try{output.write(encrypted);privateTokenFile.finishWrite(output)}
   catch(error:Exception){privateTokenFile.failWrite(output);throw error}
   finally{encrypted.fill(0)}
  }finally{data.fill(0)}
 }
 private fun packageFlags()=if(Build.VERSION.SDK_INT>=28)PackageManager.GET_SIGNING_CERTIFICATES else PackageManager.GET_SIGNATURES
 @Suppress("DEPRECATION") private fun signer(info:PackageInfo):X509Certificate{
  val signatures=if(Build.VERSION.SDK_INT>=28){
   val signing=checkNotNull(info.signingInfo);require(!signing.hasMultipleSigners());signing.apkContentsSigners
  }else{info.signatures}
  require(signatures?.size==1)
  return CertificateFactory.getInstance("X.509").generateCertificate(signatures!!.single().toByteArray().inputStream()) as X509Certificate
 }
 @Suppress("DEPRECATION") private fun code(info:PackageInfo)=if(Build.VERSION.SDK_INT>=28)info.longVersionCode else info.versionCode.toLong()
 private fun installed():AwgUpdateContract.Installed{
  @Suppress("DEPRECATION") val info=pm.getPackageInfo(app.packageName,packageFlags())
  val certificate=signer(info)
  return AwgUpdateContract.Installed(app.packageName,code(info),AwgEnginePinRc.TAG,
   AwgUpdateContract.sha256(certificate.encoded),certificate.publicKey,AwgEnginePinRc.ANDROID_COMMIT,AwgEnginePinRc.GO_TAG,AwgEnginePinRc.GO_COMMIT,AwgEnginePinRc.GO_SUM)
 }
 private fun verify(raw:ByteArray):AwgCatalog=try{
  AwgUpdateContract.verify(raw,installed(),System.currentTimeMillis()/1000){
   android.util.Base64.decode(it,android.util.Base64.NO_WRAP)
  }
 }catch(error:AwgUpdateContract.AlreadyCurrent){throw error}
  catch(error:AwgUpdateContract.OlderCatalog){throw error}
  catch(error:AwgUpdateContract.InvalidSignature){throw error}
  catch(error:AwgUpdateContract.CatalogExpired){throw error}
  catch(_:Exception){throw AwgUpdateFailure(AwgUpdateIssue.InvalidCatalog)}
 private fun requiredToken():String=privateToken()?:throw AwgUpdateFailure(AwgUpdateIssue.MissingToken)
 private fun githubFailure(conn:HttpURLConnection,code:Int):AwgUpdateFailure=
  AwgUpdateFailure(AwgUpdateDiagnostics.privateHttp(code,
   conn.getHeaderField("X-RateLimit-Remaining")=="0"||!conn.getHeaderField("Retry-After").isNullOrBlank()))
 /** Only local metadata validation is wrapped; no network exceptions are
  * mislabeled as token or signature failures. */
 private inline fun <T> metadata(block:()->T):T=try{block()}
  catch(error:AwgUpdateFailure){throw error}
  catch(_:Exception){throw AwgUpdateFailure(AwgUpdateIssue.InvalidCatalog)}
 private fun requireAssetResponse(conn:HttpURLConnection){
  val code=conn.responseCode
  if(code==200)return
  if(conn.url.host=="api.github.com")throw githubFailure(conn,code)
  // CDN 403 means the signed download URL failed, not that the PAT is bad.
  throw AwgUpdateFailure(if(code==429)AwgUpdateIssue.RateLimited else AwgUpdateIssue.AssetUnavailable)
 }
 fun configuredCatalog():String=prefs.getString("catalog",null)?.let{runCatching{AwgUpdateContract.catalogUri(it).toASCIIString()}.getOrNull()}?:""
 fun saveCatalog(value:String){
  val clean=if(value.isBlank())""else AwgUpdateContract.catalogUri(value.trim()).toASCIIString()
  check(prefs.edit().putString("catalog",clean).commit())
 }
 private fun bounded(input:InputStream,limit:Int):ByteArray{
  val output=ByteArrayOutputStream();val buffer=ByteArray(4096)
  try{while(true){val n=input.read(buffer);if(n<0)break;if(n==0)continue;require(output.size()+n<=limit);output.write(buffer,0,n)}
   return output.toByteArray()
  }finally{buffer.fill(0)}
 }
 private fun http(uri:URI,proxy:SubscriptionFetchProxy?,network:Network?=null):HttpURLConnection{
  require(uri.scheme=="https"&&uri.host!=null&&uri.userInfo==null)
  require(proxy==null||network==null)
  val connection=if(network!=null)network.openConnection(uri.toURL()) else if(proxy==null)uri.toURL().openConnection()else uri.toURL().openConnection(Proxy(Proxy.Type.SOCKS,InetSocketAddress(proxy.host,proxy.port)))
  return (connection as HttpURLConnection).apply{
   requestMethod="GET";instanceFollowRedirects=false;connectTimeout=8000;readTimeout=20000
   setRequestProperty("Accept-Encoding","identity")
  }
 }
 private fun json(url:String,proxy:SubscriptionFetchProxy?,network:Network?):org.json.JSONObject{
  val uri=URI(url);require(uri.host=="api.github.com")
  val conn=http(uri,proxy,network);conn.setRequestProperty("Accept","application/vnd.github+json")
  try{
   require(conn.responseCode==200)
   return org.json.JSONObject(conn.inputStream.use{bounded(it,128*1024)}.toString(Charsets.UTF_8))
  }finally{conn.disconnect()}
 }
 /** Official metadata, no executable code. Resolve annotated tag object and commit. */
 suspend fun officialRelease():Release=withContext(Dispatchers.IO){
  val proxy=OlcboxVpnState.channelProxy
  require(!OlcboxVpnState.awgDirectPending366){"Подключение ещё устанавливается"}
  val network=OlcboxVpnState.awgDirectNetwork366
  withProxyAuthentication(proxy){
  val latest=json("https://api.github.com/repos/amnezia-vpn/amneziawg-android/releases/latest",proxy,network)
  require(!latest.getBoolean("draft")&&!latest.getBoolean("prerelease"))
  val tag=latest.getString("tag_name")
  AwgUpdateContract.compareTag(tag,AwgEnginePinRc.TAG) // tag shape
  val obj=json("https://api.github.com/repos/amnezia-vpn/amneziawg-android/git/ref/tags/$tag",proxy,network).getJSONObject("object")
  var sha=obj.getString("sha");var type=obj.getString("type")
  require(sha.matches(Regex("[0-9a-f]{40}")))
  if(type=="tag"){
   val annotated=json("https://api.github.com/repos/amnezia-vpn/amneziawg-android/git/tags/$sha",proxy,network).getJSONObject("object")
   sha=annotated.getString("sha");type=annotated.getString("type")
  }
  require(type=="commit"&&sha.matches(Regex("[0-9a-f]{40}")))
  Release(tag,sha)
  }
 }
 /** The only supported private source. A manually provisioned fine-grained
  * repository Contents read token is never attached to a redirect or another host. */
 private fun privateApi(path:String,token:String,proxy:SubscriptionFetchProxy?,network:Network?,accept:String):HttpURLConnection{
  require(path.matches(Regex("/repos/semenovidentify-dev/obhodus-updates/releases/(latest|assets/[1-9][0-9]{0,18})")))
  return http(URI("https://api.github.com"+path),proxy,network).apply{
   setRequestProperty("Accept",accept)
   setRequestProperty("Authorization","Bearer "+token)
   setRequestProperty("X-GitHub-Api-Version","2022-11-28")
  }
 }
 private fun privateAsset(id:Long,token:String,proxy:SubscriptionFetchProxy?,network:Network?):HttpURLConnection{
  require(id>0)
  val api=privateApi("/repos/semenovidentify-dev/obhodus-updates/releases/assets/$id",token,proxy,network,"application/octet-stream")
  try{
   when(api.responseCode){
    200->return api
    302,303,307->{
     val target=try{AwgUpdateContract.githubAssetRedirect(checkNotNull(api.getHeaderField("Location")))}
      catch(_:Exception){throw AwgUpdateFailure(AwgUpdateIssue.InvalidOrigin)}
     api.disconnect()
     // No bearer, cookies or referrer on the signed CDN URL.
     return http(target,proxy,network)
    }
    else->throw githubFailure(api,api.responseCode)
   }
  }catch(error:Exception){api.disconnect();throw error}
 }
 suspend fun checkPrivateRelease():PrivateCandidate=withContext(Dispatchers.IO){
  val token=requiredToken()
  val proxy=OlcboxVpnState.channelProxy
  if(OlcboxVpnState.awgDirectPending366)throw AwgUpdateFailure(AwgUpdateIssue.ConnectionPending)
  val network=OlcboxVpnState.awgDirectNetwork366
  withProxyAuthentication(proxy){
   val api=privateApi("/repos/semenovidentify-dev/obhodus-updates/releases/latest",token,proxy,network,"application/vnd.github+json")
   val body=try{
    val code=api.responseCode
    if(code!=200)throw githubFailure(api,code)
    api.inputStream.use{bounded(it,128*1024)}
   }finally{api.disconnect()}
   val assets=metadata{
    val release=org.json.JSONObject(body.toString(Charsets.UTF_8))
    require(!release.getBoolean("draft")&&!release.getBoolean("prerelease"))
    release.getJSONArray("assets").also{require(it.length() in 2..12)}
   }
   fun find(name:String):org.json.JSONObject=metadata{
    (0 until assets.length()).map{assets.getJSONObject(it)}.filter{it.getString("name")==name}.single()
   }
   val catalogId=metadata{
    val catalogAsset=find("catalog.awg")
    require(catalogAsset.getLong("size") in 128L..AwgUpdateContract.MAX_CATALOG.toLong())
    catalogAsset.getLong("id").also{require(it>0)}
   }
   if(OlcboxVpnState.channelProxy!=proxy||OlcboxVpnState.awgDirectNetwork366!=network)
    throw AwgUpdateFailure(AwgUpdateIssue.ConnectionChanged)
   val conn=privateAsset(catalogId,token,proxy,network)
   val catalog=try{
    requireAssetResponse(conn)
    verify(conn.inputStream.use{bounded(it,AwgUpdateContract.MAX_CATALOG)})
   }finally{conn.disconnect()}
   // verify() only returns a strictly NEWER candidate; authenticated older or
   // equal catalogs cannot reach asset lookup or downloading.
   val apkId=metadata{
    val apk=find(catalog.apkName)
    require(apk.getLong("size")==catalog.apkSize)
    apk.getLong("id").also{require(it>0)}
   }
   PrivateCandidate(catalog,apkId,proxy,network)
  }
 }
 suspend fun downloadPrivateRelease(candidate:PrivateCandidate,progress:(Float)->Unit={}):VerifiedApk=withContext(Dispatchers.IO){
  if(candidate.catalog.expiresAt<System.currentTimeMillis()/1000)throw AwgUpdateContract.CatalogExpired()
  require(candidate.catalog.versionCode>installed().versionCode)
  if(OlcboxVpnState.channelProxy!=candidate.proxy||OlcboxVpnState.awgDirectNetwork366!=candidate.network)
   throw AwgUpdateFailure(AwgUpdateIssue.ConnectionChanged)
  val token=requiredToken()
  pruneStalePayloads()
  withProxyAuthentication(candidate.proxy){
   val conn=privateAsset(candidate.apkAssetId,token,candidate.proxy,candidate.network)
   try{
    requireAssetResponse(conn)
    val declared=conn.contentLengthLong
    require(declared==-1L||declared==candidate.catalog.apkSize)
    VerifiedApk(candidate.catalog,conn.inputStream.use{writePayload(it,candidate.catalog,progress)})
   }finally{conn.disconnect()}
  }
 }
 suspend fun checkCatalog(url:String):VerifiedCatalog=withContext(Dispatchers.IO){
  val proxy=OlcboxVpnState.channelProxy
  require(!OlcboxVpnState.awgDirectPending366){"Подключение ещё устанавливается"}
  val network=OlcboxVpnState.awgDirectNetwork366
  withProxyAuthentication(proxy){
  val uri=AwgUpdateContract.catalogUri(url);val conn=http(uri,proxy,network)
  try{
   require(conn.responseCode==200)
   val data=conn.inputStream.use{bounded(it,AwgUpdateContract.MAX_CATALOG)}
   VerifiedCatalog(verify(data),uri,proxy,network)
  }finally{conn.disconnect()}
  }
 }
 private suspend fun writePayload(input:InputStream,catalog:AwgCatalog,progress:(Float)->Unit):File{
  require(dir.isDirectory||dir.mkdirs())
  val file=File.createTempFile("obhodus-awg-verified-", ".apk",dir)
  val digest=MessageDigest.getInstance("SHA-256");val buf=ByteArray(64*1024);var count=0L;var lastPercent=-1
  try{
   file.outputStream().use{out->
    while(true){
     coroutineContext.ensureActive()
     val n=input.read(buf);if(n<0)break;if(n==0)continue
     count+=n;require(count<=catalog.apkSize&&count<=AwgUpdateContract.MAX_APK)
     out.write(buf,0,n);digest.update(buf,0,n)
     val percent=(count*100/catalog.apkSize).toInt()
     if(percent!=lastPercent){lastPercent=percent;withContext(Dispatchers.Main.immediate){progress(percent/100f)}}
    }
    out.fd.sync()
   }
   val hash=digest.digest().joinToString(""){"%02x".format(it.toInt()and 255)}
   require(AwgUpdateContract.matchPayload(catalog,count,hash))
   verifyArchive(file,catalog)
   return file
  }catch(e:Exception){file.delete();throw e}finally{buf.fill(0)}
 }
 @Suppress("DEPRECATION")
 private fun verifyArchive(file:File,catalog:AwgCatalog){
  val own=installed()
  require(file.canonicalFile.parentFile==dir.canonicalFile&&file.isFile)
  require(catalog.packageName==own.packageName&&catalog.versionCode>own.versionCode&&catalog.signerSha256==own.signerSha256&&
     catalog.expiresAt>=System.currentTimeMillis()/1000)
  val info=checkNotNull(pm.getPackageArchiveInfo(file.absolutePath,packageFlags()))
  require(info.packageName==own.packageName&&code(info)==catalog.versionCode&&info.versionName==catalog.versionName)
  require(AwgUpdateContract.sha256(signer(info).encoded)==own.signerSha256)
 }
 suspend fun download(candidate:VerifiedCatalog,progress:(Float)->Unit={}):VerifiedApk=withContext(Dispatchers.IO){
  // The trusted signed catalog is already in memory; no browser link/redirect.
  require(candidate.catalog.expiresAt>=System.currentTimeMillis()/1000)
  val proxy=candidate.proxy
  require(OlcboxVpnState.channelProxy==proxy&&OlcboxVpnState.awgDirectNetwork366==candidate.network){"Подключение изменилось"}
  pruneStalePayloads()
  withProxyAuthentication(proxy){
  // When a verified transport is active, use its existing authenticated
  // loopback front. If it disappears this request fails; never retry direct.
  val conn=http(AwgUpdateContract.apkUri(candidate.uri,candidate.catalog.apkName),proxy,candidate.network)
  try{
   require(conn.responseCode==200)
   val declared=conn.contentLengthLong
   require(declared==-1L || declared==candidate.catalog.apkSize)
   val file=conn.inputStream.use{writePayload(it,candidate.catalog,progress)}
   VerifiedApk(candidate.catalog,file)
  }finally{conn.disconnect()}
  }
 }
 /** User-selected generated ZIP: catalog first, exact apk second, no extraction paths. */
 suspend fun importBundle(uri:Uri,progress:(Float)->Unit={}):VerifiedApk=withContext(Dispatchers.IO){
  pruneStalePayloads()
  var staged:File?=null
  try{
   ZipInputStream(checkNotNull(app.contentResolver.openInputStream(uri))).use{z->
    val first=checkNotNull(z.nextEntry)
    require(!first.isDirectory&&first.name=="catalog.awg")
    val catalog=verify(bounded(z,AwgUpdateContract.MAX_CATALOG));z.closeEntry()
    val second=checkNotNull(z.nextEntry)
    require(!second.isDirectory&&second.name==catalog.apkName)
    val file=writePayload(z,catalog,progress);staged=file
    z.closeEntry();require(z.nextEntry==null)
    VerifiedApk(catalog,file)
   }
  }catch(e:Exception){staged?.delete();throw e}
 }
 suspend fun verifyForInstall(apk:VerifiedApk)=withContext(Dispatchers.IO){
  require(apk.file.length()==apk.catalog.apkSize)
  val digest=MessageDigest.getInstance("SHA-256")
  apk.file.inputStream().use{input->
   val b=ByteArray(64*1024);var n: Int
   while(input.read(b).also{n=it}>=0){coroutineContext.ensureActive();if(n>0)digest.update(b,0,n)}
  }
  require(AwgUpdateContract.matchPayload(apk.catalog,apk.file.length(),digest.digest().joinToString(""){"%02x".format(it.toInt()and 255)}))
  verifyArchive(apk.file,apk.catalog)
 }
 fun canInstall()=Build.VERSION.SDK_INT<26||pm.canRequestPackageInstalls()
 fun permissionSettings()=Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.parse("package:${app.packageName}")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
 /** Caller must have just revalidated the complete APK after explicit user tap. */
 fun installIntent(apk:VerifiedApk):Intent{
  require(canInstall())
  val uri=FileProvider.getUriForFile(app,"${app.packageName}.fileprovider",apk.file)
  return Intent(Intent.ACTION_VIEW).setDataAndType(uri,"application/vnd.android.package-archive")
    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_GRANT_READ_URI_PERMISSION)
 }
 private fun pruneStalePayloads(){
  val cutoff=System.currentTimeMillis()-24L*60*60*1000
  dir.listFiles()?.filter{it.isFile&&it.name.startsWith("obhodus-awg-verified-")&&it.lastModified()<cutoff}?.forEach{it.delete()}
 }
 fun discard(apk:VerifiedApk?){apk?.file?.takeIf{it.parentFile==dir&&it.name.startsWith("obhodus-awg-verified-")}?.delete()}
}
