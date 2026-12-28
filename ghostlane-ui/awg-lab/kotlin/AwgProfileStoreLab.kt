package org.olcbox.app.awglab

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import java.io.File
import java.io.ByteArrayOutputStream
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Local encrypted profile storage prototype; no syncing, logs or plaintext files. */
internal class AwgProfileStoreLab(context:Context){
 private val app=context.applicationContext
 private val file=AtomicFile(File(app.noBackupFilesDir,"obhodus-awg-profile-v1.enc"))
 private val aad="obhodus-awg-profile-v1:${app.packageName}".toByteArray(Charsets.UTF_8)
 companion object{
  private val lock=Any()
  private const val ALIAS="obhodus.awg.profile.v1"
  private val MAGIC=byteArrayOf(79,65,87,71,1) // OAWG version 1
  private const val MAX=64*1024
 }
 private fun key(create:Boolean):SecretKey {
  val store=KeyStore.getInstance("AndroidKeyStore").apply {load(null)}
  (store.getKey(ALIAS,null) as? SecretKey)?.let{return it}
  check(create){"Ключ профиля недоступен"}
  val gen=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore")
  gen.init(KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
   .setKeySize(256).setBlockModes(KeyProperties.BLOCK_MODE_GCM)
   .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
   .setRandomizedEncryptionRequired(true).build())
  return gen.generateKey()
 }
 private fun readCiphertext():ByteArray? {
  val input=try{file.openRead()}catch(e:java.io.FileNotFoundException){
   if(file.baseFile.exists())throw e
   return null
  }
  input.use { stream ->
   val out=ByteArrayOutputStream(); val buf=ByteArray(4096)
   while(true){val n=stream.read(buf);if(n<0)break;if(n==0)continue
    require(out.size()+n<=MAX+64){"Профиль повреждён"};out.write(buf,0,n)}
   return out.toByteArray()
  }
 }
 private fun decrypt(blob:ByteArray):ByteArray {
  require(blob.size>=MAGIC.size+12+16&&blob.copyOfRange(0,MAGIC.size).contentEquals(MAGIC)){"Профиль повреждён"}
  val iv=blob.copyOfRange(MAGIC.size,MAGIC.size+12)
  val c=Cipher.getInstance("AES/GCM/NoPadding")
  c.init(Cipher.DECRYPT_MODE,key(false),GCMParameterSpec(128,iv))
  c.updateAAD(aad)
  return c.doFinal(blob,MAGIC.size+12,blob.size-MAGIC.size-12).also{require(it.size in 1..MAX)}
 }
 /** Caller must clear returned bytes when done. Never display raw keys. */
 fun read():ByteArray?=synchronized(lock){readCiphertext()?.let(::decrypt)}
 /** Official parser validates before this explicit local write. Caller clears input. */
 fun replaceValidated(bytes:ByteArray){
  require(bytes.size in 1..MAX)
  synchronized(lock){
   val previous=readCiphertext()
   // Do not create a replacement key transparently for an unreadable old profile.
   if(previous!=null){decrypt(previous).fill(0)}
   val c=Cipher.getInstance("AES/GCM/NoPadding")
   c.init(Cipher.ENCRYPT_MODE,key(previous==null));c.updateAAD(aad)
   require(c.iv.size==12)
   val blob=MAGIC+c.iv+c.doFinal(bytes)
   val out=file.startWrite()
   try{
    out.write(blob);out.fd.sync()
   }catch(e:Exception){file.failWrite(out);throw e}
   file.finishWrite(out)
   val confirmed=read()
   check(confirmed!=null){"Не удалось подтвердить сохранение"}
   try{check(confirmed.contentEquals(bytes)){"Не удалось подтвердить сохранение"}}
   finally{confirmed.fill(0)}
  }
 }
}
