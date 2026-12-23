package com.dayprogress.widget;
import android.content.*; import android.security.keystore.*; import android.util.Base64;
import java.security.KeyStore; import javax.crypto.*; import javax.crypto.spec.GCMParameterSpec;
import java.net.URI;
final class Config {
 static final String PREF="widget_config", KEY="progress_widget_key";
 static SharedPreferences prefs(Context c){return c.getSharedPreferences(PREF,Context.MODE_PRIVATE);}
 static String origin(String input) throws Exception {URI u=new URI(input.trim());if(!"https".equals(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null||u.getQuery()!=null||u.getFragment()!=null)throw new IllegalArgumentException("Нужен HTTPS-адрес сайта");return new URI("https",null,u.getHost(),u.getPort(),null,null,null).toASCIIString();}
 static javax.crypto.SecretKey key() throws Exception{KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);if(ks.containsAlias(KEY))return (javax.crypto.SecretKey)ks.getKey(KEY,null);KeyGenerator g=KeyGenerator.getInstance("AES","AndroidKeyStore");g.init(new KeyGenParameterSpec.Builder(KEY,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());return g.generateKey();}
 static void save(Context c,String url,String token) throws Exception {String base=origin(url);Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key());String iv=Base64.encodeToString(cipher.getIV(),Base64.NO_WRAP);String enc=Base64.encodeToString(cipher.doFinal(token.trim().getBytes(java.nio.charset.StandardCharsets.UTF_8)),Base64.NO_WRAP);prefs(c).edit().putString("base",base).putString("iv",iv).putString("token",enc).remove("days").remove("money").remove("updated").apply();}
 static String token(Context c)throws Exception {SharedPreferences p=prefs(c);String enc=p.getString("token",""),iv=p.getString("iv","");if(enc.isEmpty()||iv.isEmpty())return "";Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,Base64.decode(iv,Base64.NO_WRAP)));return new String(cipher.doFinal(Base64.decode(enc,Base64.NO_WRAP)),java.nio.charset.StandardCharsets.UTF_8);}
 static String base(Context c){return prefs(c).getString("base","");}
}