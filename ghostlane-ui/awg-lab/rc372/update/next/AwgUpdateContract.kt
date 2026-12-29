// SPDX-License-Identifier: Apache-2.0
package org.olcbox.app.awgupdate

import java.net.URI
import java.security.PublicKey
import java.security.Signature
import java.security.MessageDigest

/** Canonical, bounded, signed catalog. No JSON ambiguity, no downloaded code. */
internal data class AwgCatalog(
 val packageName:String,val versionCode:Long,val versionName:String,
 val awgTag:String,val androidCommit:String,val goTag:String,val goCommit:String,val goSum:String,
 val apkName:String,val apkSize:Long,val apkSha256:String,val signerSha256:String,
 val issuedAt:Long,val expiresAt:Long
)
internal object AwgUpdateContract{
 class AlreadyCurrent:IllegalStateException("Нет более новой подписанной версии")
 // A valid older signed catalog is a normal update result, never a candidate.
 class OlderCatalog(val versionCode:Long):IllegalStateException("Установлена более новая версия")
 class InvalidSignature:SecurityException("Подпись каталога не совпадает")
 class CatalogExpired:IllegalStateException("Срок действия каталога истёк")
 const val MAX_CATALOG=16*1024
 const val MAX_APK=128L*1024*1024
 const val HEADER="OBHODUS-AWG-CATALOG-V1"
 private val fields=listOf("channel","package","versionCode","versionName","awgTag","androidCommit","goTag","goCommit","goSum",
  "apkName","apkSize","apkSha256","signerSha256","issuedAt","expiresAt")
 private val hex=Regex("[0-9a-f]{64}")
 private val git=Regex("[0-9a-f]{40}")
 private val tag=Regex("v[0-9]{1,6}\\.[0-9]{1,6}\\.[0-9]{1,9}")
 private const val VERSION = """[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}(?:-rc\.[1-9][0-9]{0,3})?"""
 private val appVersion=Regex(VERSION)
 private val apkFile=Regex("""Obhodus-$VERSION-AWG-RC-arm64\.apk""")
 private val sum=Regex("h1:[A-Za-z0-9+/]{43}=")
 data class Installed(val packageName:String,val versionCode:Long,val awgTag:String,val signerSha256:String,val signingKey:PublicKey,
  val androidCommit:String,val goTag:String,val goCommit:String,val goSum:String)
 fun sha256(bytes:ByteArray):String=MessageDigest.getInstance("SHA-256").digest(bytes).joinToString(""){"%02x".format(it.toInt() and 255)}
 fun compareTag(a:String,b:String):Int{
  require(tag.matches(a)&&tag.matches(b))
  val av=a.drop(1).split('.').map{it.toLong()};val bv=b.drop(1).split('.').map{it.toLong()}
  for(i in 0..2)if(av[i]!=bv[i])return av[i].compareTo(bv[i])
  return 0
 }
 /** All parsers fail closed. No URL, APK or action is used until signature verifies. */
 fun verify(raw:ByteArray,installed:Installed,now:Long,decodeSignature:(String)->ByteArray):AwgCatalog{
  require(raw.size in 128..MAX_CATALOG&&raw.all{it==10.toByte() || (it.toInt() and 255) in 32..126})
  val text=raw.toString(Charsets.US_ASCII)
  require(text.endsWith("\n"))
  val lines=text.dropLast(1).split('\n')
  require(lines.size==fields.size+2&&lines[0]==HEADER)
  val values=fields.mapIndexed{i,k->
   val line=lines[i+1];require(line.startsWith("$k="));line.substring(k.length+1).also{require(it.isNotBlank())}
  }
  val sigLine=lines.last()
  require(sigLine.startsWith("signature="))
  val sigText=sigLine.substring("signature=".length)
  if(sigText.length !in 100..1400||!sigText.matches(Regex("[A-Za-z0-9+/]+={0,2}")))throw InvalidSignature()
  val payload=lines.dropLast(1).joinToString("\n",postfix="\n").toByteArray(Charsets.US_ASCII)
  val signature=try{decodeSignature(sigText)}catch(_:IllegalArgumentException){throw InvalidSignature()}
  require(installed.signingKey.algorithm=="RSA")
  val verifier=Signature.getInstance("SHA256withRSA")
  verifier.initVerify(installed.signingKey);verifier.update(payload)
  val authentic=try{verifier.verify(signature)}catch(_:java.security.SignatureException){false}
  if(!authentic)throw InvalidSignature()
  val m=fields.zip(values).toMap()
  fun v(k:String)=m.getValue(k)
  require(v("channel")=="awg-rc")
  val version=v("versionCode").toLong()
  val size=v("apkSize").toLong()
  val issued=v("issuedAt").toLong()
  val expires=v("expiresAt").toLong()
  require(v("package")==installed.packageName&&version in 1L..Int.MAX_VALUE.toLong())
  require(appVersion.matches(v("versionName"))&&tag.matches(v("awgTag"))&&tag.matches(v("goTag")))
  val androidOrder=compareTag(v("awgTag"),installed.awgTag)
  require(git.matches(v("androidCommit"))&&git.matches(v("goCommit"))&&sum.matches(v("goSum")))
  val goOrder=compareTag(v("goTag"),installed.goTag)
  if(v("awgTag")==installed.awgTag) require(v("androidCommit")==installed.androidCommit&&v("goTag")==installed.goTag&&v("goCommit")==installed.goCommit&&v("goSum")==installed.goSum){"Изменились проверенные исходники текущего тега"}
  if(v("goTag")==installed.goTag)require(v("goCommit")==installed.goCommit&&v("goSum")==installed.goSum){"Изменились исходники текущего Go-тега"}
  require(apkFile.matches(v("apkName"))&&v("apkName")=="Obhodus-${v("versionName")}-AWG-RC-arm64.apk")
  require(size in 1024..MAX_APK&&hex.matches(v("apkSha256"))&&hex.matches(v("signerSha256")))
  require(v("signerSha256")==installed.signerSha256)
  require(issued in 1..now+300L&&expires>issued&&expires-issued<=30L*86400)
  if(expires<now)throw CatalogExpired()
  // Only fully authenticated, structurally valid, unexpired catalogs reach
  // the benign older/current classification. Older engine pins can describe
  // a historical release but can never become a downloadable candidate.
  if(version<installed.versionCode)throw OlderCatalog(version)
  require(androidOrder>=0&&goOrder>=0)
  if(version==installed.versionCode){require(v("awgTag")==installed.awgTag);throw AlreadyCurrent()}
  require(version>installed.versionCode){"Обновление старее установленной версии"}
  return AwgCatalog(v("package"),version,v("versionName"),v("awgTag"),v("androidCommit"),v("goTag"),v("goCommit"),v("goSum"),
   v("apkName"),size,v("apkSha256"),v("signerSha256"),issued,expires)
 }
 /** Only GitHub's signed download CDN may be followed, with no bearer header. */
 fun githubAssetRedirect(text:String):URI{
  require(text.length in 10..8192&&text.none{it.isWhitespace()||it=='\\'})
  val uri=URI(text)
  require(uri.scheme=="https"&&uri.host in setOf("release-assets.githubusercontent.com","objects.githubusercontent.com","github-releases.githubusercontent.com"))
  require(uri.userInfo==null&&uri.fragment==null&&(uri.port==-1||uri.port==443))
  require(uri.rawPath.startsWith("/")&&uri.rawQuery!=null)
  return uri
 }
 fun catalogUri(text:String):URI{
  require(text.length in 10..1024&&text.none{it.isWhitespace()||it=='\\'||it=='%'})
  val uri=URI(text)
  require(uri.scheme=="https"&&uri.host!=null&&uri.userInfo==null&&uri.query==null&&uri.fragment==null)
  require(uri.port==-1||uri.port in 1..65535)
  require(uri.rawPath.endsWith("/catalog.awg")&&uri.normalize()==uri&&uri.rawPath.split('/').none{it=="."||it==".."})
  return uri
 }
 fun apkUri(catalog:URI,apk:String):URI{
  require(apkFile.matches(apk))
  val clean=catalogUri(catalog.toASCIIString())
  val result=clean.resolve(apk)
  require(result.scheme==clean.scheme&&result.host==clean.host&&result.port==clean.port&&result.userInfo==null&&result.query==null&&result.fragment==null)
  return result
 }
 fun matchPayload(catalog:AwgCatalog,size:Long,sha:String)=size==catalog.apkSize&&
   MessageDigest.isEqual(sha.toByteArray(Charsets.US_ASCII),catalog.apkSha256.toByteArray(Charsets.US_ASCII))
}


// No server response body, URL, token or exception detail is exposed in UI.
internal enum class AwgUpdateIssue {
 MissingToken, Unauthorized, Forbidden, NotFound, RateLimited, GithubUnavailable,
 AssetUnavailable, InvalidCatalog, InvalidOrigin, ConnectionPending, ConnectionChanged
}
internal class AwgUpdateFailure(val issue:AwgUpdateIssue):IllegalStateException(issue.name)
internal object AwgUpdateDiagnostics {
 fun privateHttp(code:Int,rateLimited:Boolean=false):AwgUpdateIssue=when{
  code==429||code==403&&rateLimited->AwgUpdateIssue.RateLimited
  code==401->AwgUpdateIssue.Unauthorized
  code==403->AwgUpdateIssue.Forbidden
  code==404->AwgUpdateIssue.NotFound
  else->AwgUpdateIssue.GithubUnavailable
 }
 fun needsTokenReview(issue:AwgUpdateIssue)=issue in setOf(AwgUpdateIssue.MissingToken,AwgUpdateIssue.Unauthorized,AwgUpdateIssue.Forbidden,AwgUpdateIssue.NotFound)
 fun message(issue:AwgUpdateIssue):String=when(issue){
  AwgUpdateIssue.MissingToken->"Токен GitHub не сохранён. Подключите доступ к обновлениям."
  AwgUpdateIssue.Unauthorized->"Токен GitHub недействителен или истёк. Создайте новый."
  AwgUpdateIssue.Forbidden->"Нет доступа к obhodus-updates. Проверьте разрешение на чтение."
  AwgUpdateIssue.NotFound->"Репозиторий или релиз недоступен. Проверьте доступ к obhodus-updates."
  AwgUpdateIssue.RateLimited->"GitHub временно ограничил запросы. Попробуйте позже."
  AwgUpdateIssue.GithubUnavailable->"GitHub временно недоступен. Попробуйте позже."
  AwgUpdateIssue.AssetUnavailable->"Файл обновления недоступен. Повторите проверку позже."
  AwgUpdateIssue.InvalidCatalog->"Каталог обновлений не прошёл проверку. Установка заблокирована."
  AwgUpdateIssue.InvalidOrigin->"Источник файла обновления не прошёл проверку. Установка заблокирована."
  AwgUpdateIssue.ConnectionPending->"Подключение ещё устанавливается. Попробуйте после подключения."
  AwgUpdateIssue.ConnectionChanged->"Подключение изменилось. Повторите проверку обновлений."
 }
}
