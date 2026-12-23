package com.dayprogress.widget;
import android.content.*; import android.security.keystore.*; import android.util.Base64;
import java.security.KeyStore; import javax.crypto.*; import javax.crypto.spec.GCMParameterSpec;
import java.net.URI;
final class Config {
 static final String PREF="widget_config", KEY="progress_widget_key";
 static SharedPreferences prefs(Context c){return c.getSharedPreferences(PREF,Context.MODE_PRIVATE);}
 static String origin(String input) throws Exception {URI u=new URI(input.trim());if(!"https".equals(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null||u.getQuery()!=null||u.getFragment()!=null)throw new IllegalArgumentException("Нужен HTTPS-адрес сайта");return new URI("https",null,u.getHost(),u.getPort(),null,null,null).toASCIIString();}
 static javax.crypto.SecretKey key(boolean create) throws Exception{KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);if(ks.containsAlias(KEY))return (javax.crypto.SecretKey)ks.getKey(KEY,null);if(!create)throw new IllegalStateException("Ключ недоступен");KeyGenerator g=KeyGenerator.getInstance("AES","AndroidKeyStore");g.init(new KeyGenParameterSpec.Builder(KEY,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());return g.generateKey();}
 static synchronized void save(Context c,String url,String token) throws Exception {String base=origin(url);
 token=token.trim(); String oldBase=base(c);
 if(token.isEmpty()){if(oldBase.equals(base)&&!token(c).isEmpty())return;throw new IllegalArgumentException("Нужен ключ доступа");}
 if(oldBase.equals(base)){try{if(token.equals(token(c)))return;}catch(Exception ignored){}}Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key(true));String iv=Base64.encodeToString(cipher.getIV(),Base64.NO_WRAP);String enc=Base64.encodeToString(cipher.doFinal(token.trim().getBytes(java.nio.charset.StandardCharsets.UTF_8)),Base64.NO_WRAP);if(!prefs(c).edit().putString("base",base).putString("iv",iv).putString("token",enc).putLong("revision",prefs(c).getLong("revision",0)+1).remove("days").remove("money").remove("updated").remove("error").commit())throw new IllegalStateException("Не удалось сохранить настройки");}
 static String token(Context c)throws Exception {SharedPreferences p=prefs(c);String enc=p.getString("token",""),iv=p.getString("iv","");if(enc.isEmpty()||iv.isEmpty())return "";Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.DECRYPT_MODE,key(false),new GCMParameterSpec(128,Base64.decode(iv,Base64.NO_WRAP)));return new String(cipher.doFinal(Base64.decode(enc,Base64.NO_WRAP)),java.nio.charset.StandardCharsets.UTF_8);}
 static final class Connection {
 final String base,token;final long revision;
 Connection(String base,String token,long revision){this.base=base;this.token=token;this.revision=revision;}
 @Override public String toString(){return "Connection(redacted)";}
 }
 static synchronized Connection snapshot(Context c)throws Exception{return new Connection(base(c),token(c),prefs(c).getLong("revision",0));}
 static synchronized void success(Context c,Connection s,int days,long money){if(prefs(c).getLong("revision",0)!=s.revision)return;prefs(c).edit().putInt("days",days).putLong("money",money).putLong("updated",System.currentTimeMillis()).remove("error").apply();}
 static synchronized void failure(Context c,Connection s){failureRevision(c,s.revision);}
 static synchronized void failureRevision(Context c,long revision){if(prefs(c).getLong("revision",0)==revision)prefs(c).edit().putString("error","Не удалось обновить").apply();}
 static String base(Context c){return prefs(c).getString("base","");}
}