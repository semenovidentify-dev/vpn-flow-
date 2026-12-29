package org.olcbox.app.awgupdate
import java.security.KeyPairGenerator
import java.security.Signature
import java.util.Base64

fun main(){
 val good=KeyPairGenerator.getInstance("RSA").apply{initialize(2048)}.generateKeyPair()
 val wrong=KeyPairGenerator.getInstance("RSA").apply{initialize(2048)}.generateKeyPair()
 val now=1800000000L;val fp="1".repeat(64)
 val installed=AwgUpdateContract.Installed("org.proofkit.fixture",100601,"v3.1.20260814",fp,good.public,"1".repeat(40),"v3.1.20260814","2".repeat(40),"h1:"+"3".repeat(43)+"=")
 val payload=listOf(AwgUpdateContract.HEADER,"channel=awg-rc","package=org.proofkit.fixture","versionCode=100602","versionName=36.0.2",
  "awgTag=v3.1.20260815","androidCommit="+"a".repeat(40),"goTag=v3.1.20260815","goCommit="+"b".repeat(40),
  "goSum=h1:"+"c".repeat(43)+"=","apkName=Obhodus-36.0.2-AWG-RC-arm64.apk","apkSize=1024","apkSha256="+"d".repeat(64),
  "signerSha256=$fp","issuedAt="+(now-60),"expiresAt="+(now+3600)).joinToString("\n",postfix="\n")
 fun sign(s:String,bad:Boolean=false):ByteArray{
  val signer=Signature.getInstance("SHA256withRSA");signer.initSign(if(bad)wrong.private else good.private)
  signer.update(s.toByteArray(Charsets.US_ASCII))
  return (s+"signature="+Base64.getEncoder().encodeToString(signer.sign())+"\n").toByteArray(Charsets.US_ASCII)
 }
 fun verify(b:ByteArray)=AwgUpdateContract.verify(b,installed,now){Base64.getDecoder().decode(it)}
 fun rejects(s:String){check(runCatching{verify(sign(s))}.isFailure){s}}
 val rc=payload.replace("36.0.2","37.0.0-rc.1").replace("100602","101001")
 check(verify(sign(rc)).versionName=="37.0.0-rc.1")
 for(bad in listOf("37.0.0-rc.0","37.0.0-rc.01","37.0.0-rc.1/","37.0.0-beta.1","37.0.0-rc.10000"))
  rejects(rc.replace("37.0.0-rc.1",bad))
 rejects(rc.replace("apkName=Obhodus-37.0.0-rc.1","apkName=Obhodus-37.0.0-rc.2"))
 check(runCatching{verify(sign(rc,true))}.isFailure)
 val catalog=verify(sign(payload))
 check(catalog.versionCode==100602L&&catalog.apkSize==1024L)
 check(AwgUpdateContract.matchPayload(catalog,1024,"d".repeat(64)))
 check(!AwgUpdateContract.matchPayload(catalog,1023,"d".repeat(64)))
 check(!AwgUpdateContract.matchPayload(catalog,1024,"e".repeat(64)))
 check(runCatching{verify(sign(payload,true))}.isFailure)
 val tampered=sign(payload).toString(Charsets.US_ASCII).replace("100602","100603").toByteArray(Charsets.US_ASCII)
 check(runCatching{verify(tampered)}.isFailure)
 rejects(payload.replace("100602","100601"))
 val same=payload.replace("v3.1.20260815","v3.1.20260814").replace("a".repeat(40),"1".repeat(40)).replace("b".repeat(40),"2".repeat(40)).replace("c".repeat(43),"3".repeat(43))
 check(verify(sign(same)).versionCode==100602L)
 check(runCatching{verify(sign(same.replace("100602","100601")))}.exceptionOrNull() is AwgUpdateContract.AlreadyCurrent)
 rejects(same.replace("androidCommit="+"1".repeat(40),"androidCommit="+"a".repeat(40)))
 rejects(same.replace("goCommit="+"2".repeat(40),"goCommit="+"b".repeat(40)))
 rejects(same.replace("goSum=h1:"+"3".repeat(43),"goSum=h1:"+"c".repeat(43)))
 rejects(payload.replace("100602","100600"))
 rejects(payload.replace("package=org.proofkit.fixture","package=org.other"))
 rejects(payload.replace("v3.1.20260815","v3.1.20250701"))
 rejects(payload.replace("apkSize=1024","apkSize=200000000"))
 rejects(payload.replace("signerSha256=$fp","signerSha256="+"2".repeat(64)))
 rejects(payload.replace("expiresAt="+(now+3600),"expiresAt="+(now-1)))
 rejects(payload.replace("issuedAt="+(now-60),"issuedAt="+(now+1000)))
 rejects(payload.replace("channel=awg-rc","channel=awg-rc\nchannel=other"))
 rejects(payload.replace("Obhodus-36.0.2-AWG-RC-arm64.apk","../evil.apk"))
 rejects(payload.replace("androidCommit="+"a".repeat(40),"androidCommit=123"))
 rejects(payload.replace("goSum=h1:"+"c".repeat(43)+"=","goSum=invalid"))
 val u=AwgUpdateContract.catalogUri("https://test.example:8443/obhodus/catalog.awg")
 check(AwgUpdateContract.apkUri(u,catalog.apkName).toString()=="https://test.example:8443/obhodus/${catalog.apkName}")
 for(bad in listOf("http://test.example/catalog.awg","https://user:pw@test.example/catalog.awg",
  "https://test.example/a/../catalog.awg","https://test.example/catalog.awg?token=x","https://test.example/%2e/catalog.awg",
  "https://test.example/catalog.awg#x","file:///tmp/catalog.awg")){
  check(runCatching{AwgUpdateContract.catalogUri(bad)}.isFailure)
 }
 check(AwgUpdateContract.githubAssetRedirect("https://release-assets.githubusercontent.com/path?sig=test").host=="release-assets.githubusercontent.com")
 for(bad in listOf("https://example.com/a?sig=x","http://release-assets.githubusercontent.com/a?sig=x",
   "https://api.github.com/a?sig=x","https://u@release-assets.githubusercontent.com/a?sig=x",
   "https://release-assets.githubusercontent.com:8443/a?sig=x","https://release-assets.githubusercontent.com/a?sig=x#fragment")){
   check(runCatching{AwgUpdateContract.githubAssetRedirect(bad)}.isFailure)
 }
 println("AWG_SIGNED_CATALOG_TRUST_ROLLBACK_ORIGIN_DIGEST_MATRIX_PASS")
 // Valid stale stable releases are informational, never downloadable.
 val older=same.replace("100602","100600")
 val oldError=runCatching{verify(sign(older))}.exceptionOrNull()
 check(oldError is AwgUpdateContract.OlderCatalog && oldError.versionCode==100600L)
 val rcInstalled=installed.copy(versionCode=101002)
 fun verifyRc(b:ByteArray,at:Long=now)=AwgUpdateContract.verify(b,rcInstalled,at){Base64.getDecoder().decode(it)}
 val oldStable=runCatching{verifyRc(sign(same))}.exceptionOrNull()
 check(oldStable is AwgUpdateContract.OlderCatalog)
 // Expired, wrong signer, tampered, wrong current-tag pins, malformed catalog
 // and wrong package must NEVER be downgraded to informational OlderCatalog.
 check(runCatching{verifyRc(sign(same),now+3601)}.exceptionOrNull() is AwgUpdateContract.CatalogExpired)
 check(runCatching{verifyRc(sign(same,true))}.exceptionOrNull() is AwgUpdateContract.InvalidSignature)
 val oldTampered=sign(same).toString(Charsets.US_ASCII).replace("100602","100603").toByteArray(Charsets.US_ASCII)
 check(runCatching{verifyRc(oldTampered)}.exceptionOrNull() is AwgUpdateContract.InvalidSignature)
 for(bad in listOf(
  same.replace("androidCommit="+"1".repeat(40),"androidCommit="+"a".repeat(40)),
  same.replace("goCommit="+"2".repeat(40),"goCommit="+"b".repeat(40)),
  same.replace("signerSha256=$fp","signerSha256="+"9".repeat(64)),
  same.replace("package=org.proofkit.fixture","package=org.other"),
  same.replace("apkSize=1024","apkSize=1"),
  same.replace("apkSha256="+"d".repeat(64),"apkSha256=bad"),
  same.replace("apkName=Obhodus-36.0.2-AWG-RC-arm64.apk","apkName=../evil.apk"))){
  val result=runCatching{verifyRc(sign(bad))}
  check(result.isFailure&&result.exceptionOrNull() !is AwgUpdateContract.OlderCatalog)
 }
 val historical=older.replace("v3.1.20260814","v3.1.20250701")
 check(runCatching{verifyRc(sign(historical))}.exceptionOrNull() is AwgUpdateContract.OlderCatalog)
 // A *newer* app version with older AWG/Go engine pins is still forbidden.
 check(runCatching{verifyRc(sign(historical.replace("100600","101003")))}.isFailure)
 val newer=same.replace("100602","101003").replace("36.0.2","37.0.0-rc.3")
 check(verifyRc(sign(newer)).versionCode==101003L)
 check(runCatching{verifyRc(sign(newer.replace("101003","101002")))}.exceptionOrNull() is AwgUpdateContract.AlreadyCurrent)
 check(AwgUpdateDiagnostics.privateHttp(401)==AwgUpdateIssue.Unauthorized)
 check(AwgUpdateDiagnostics.privateHttp(403)==AwgUpdateIssue.Forbidden)
 check(AwgUpdateDiagnostics.privateHttp(403,true)==AwgUpdateIssue.RateLimited)
 check(AwgUpdateDiagnostics.privateHttp(404)==AwgUpdateIssue.NotFound)
 check(AwgUpdateDiagnostics.privateHttp(429)==AwgUpdateIssue.RateLimited)
 check(AwgUpdateDiagnostics.privateHttp(503)==AwgUpdateIssue.GithubUnavailable)
 check(AwgUpdateDiagnostics.needsTokenReview(AwgUpdateIssue.MissingToken))
 check(AwgUpdateDiagnostics.needsTokenReview(AwgUpdateIssue.Unauthorized))
 check(!AwgUpdateDiagnostics.needsTokenReview(AwgUpdateIssue.RateLimited))
 check(!AwgUpdateDiagnostics.needsTokenReview(AwgUpdateIssue.AssetUnavailable))
 check(AwgUpdateIssue.values().map{AwgUpdateDiagnostics.message(it)}.distinct().size==AwgUpdateIssue.values().size)
 println("RC2_AUTHENTICATED_OLDER_CATALOG_NO_DOWNLOAD_FAILURE_DIAGNOSTICS_MATRIX_PASS")
}
