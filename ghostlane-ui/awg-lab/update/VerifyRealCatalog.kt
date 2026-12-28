package org.olcbox.app.awgupdate
import java.io.File
import java.security.cert.CertificateFactory
import java.util.Base64
fun main(args:Array<String>){
 val catalogBytes=File(args[0]).readBytes()
 val cert=CertificateFactory.getInstance("X.509").generateCertificate(File(args[1]).inputStream())
 val apk=File(args[2]);val version=args[3].toLong();val tag=args[4]
 // This is a deliberately synthetic prior installation of the SAME signer,
 // not evidence the previous disposable 36.0.0 LAB can update in-place.
 val pins=catalogBytes.toString(Charsets.US_ASCII).lineSequence().filter{it.contains('=')}.associate{it.substringBefore('=') to it.substringAfter('=')}
 val installed=AwgUpdateContract.Installed("org.proofkit.app.vpnflowpixel36updateawg",version-1,tag,
  AwgUpdateContract.sha256(cert.encoded),cert.publicKey,pins.getValue("androidCommit"),pins.getValue("goTag"),pins.getValue("goCommit"),pins.getValue("goSum"))
 val decode:(String)->ByteArray={Base64.getDecoder().decode(it)}
 val c=AwgUpdateContract.verify(catalogBytes,installed,System.currentTimeMillis()/1000,decode)
 check(c.versionCode==version&&c.apkName==apk.name)
 check(AwgUpdateContract.matchPayload(c,apk.length(),AwgUpdateContract.sha256(apk.readBytes())))
 check(runCatching{AwgUpdateContract.verify(catalogBytes,installed.copy(versionCode=version),System.currentTimeMillis()/1000,decode)}.isFailure)
 println("AWG_REAL_SIGNED_APK_CATALOG_MATCH_AND_ROLLBACK_REFUSAL_PASS")
}
