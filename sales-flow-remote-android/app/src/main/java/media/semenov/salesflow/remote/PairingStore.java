package media.semenov.salesflow.remote;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import org.json.JSONObject;

/** Encrypt both origin and bearer token; never persist plain text or export the key. */
final class PairingStore {
    private static final String ALIAS="salesflow.remote.pairing.v1", FIELD="encrypted_pairing";
    private static final byte[] AAD="SalesFlowRemotePairing:v1".getBytes(StandardCharsets.US_ASCII);
    private final SharedPreferences prefs;
    PairingStore(Context c){prefs=c.getSharedPreferences("private_pairing",Context.MODE_PRIVATE);}
    boolean exists(){return prefs.contains(FIELD);}
    private KeyStore keyStore() throws Exception {
        KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);return ks;
    }
    private SecretKey key(boolean create) throws Exception {
        KeyStore ks=keyStore();
        if(ks.containsAlias(ALIAS)){
            java.security.Key k=ks.getKey(ALIAS,null);
            if(!(k instanceof SecretKey))throw new IllegalStateException("Invalid key");
            return (SecretKey)k;
        }
        if(!create)throw new IllegalStateException("Key unavailable");
        KeyGenerator g=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore");
        g.init(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256).setRandomizedEncryptionRequired(true).build());
        return g.generateKey();
    }
    void save(PairingTarget target) throws Exception {
        Cipher c=Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.ENCRYPT_MODE,key(true));c.updateAAD(AAD);
        JSONObject plain=new JSONObject().put("origin",target.origin).put("token",target.token);
        byte[] iv=c.getIV(), ct=c.doFinal(plain.toString().getBytes(StandardCharsets.UTF_8));
        if(iv.length!=12)throw new IllegalStateException("Unexpected IV");
        JSONObject box=new JSONObject().put("v",1).put("iv",Base64.encodeToString(iv,Base64.NO_WRAP))
            .put("ct",Base64.encodeToString(ct,Base64.NO_WRAP));
        if(!prefs.edit().putString(FIELD,box.toString()).commit())throw new IllegalStateException("Storage error");
    }
    PairingTarget load() throws Exception {
        String raw=prefs.getString(FIELD,null);
        if(raw==null)return null;
        if(raw.length()>4096)throw new IllegalStateException("Invalid pairing");
        JSONObject box=new JSONObject(raw);
        if(box.getInt("v")!=1)throw new IllegalStateException("Invalid version");
        byte[] iv=Base64.decode(box.getString("iv"),Base64.NO_WRAP),ct=Base64.decode(box.getString("ct"),Base64.NO_WRAP);
        if(iv.length!=12||ct.length<16||ct.length>2048)throw new IllegalStateException("Invalid payload");
        Cipher c=Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.DECRYPT_MODE,key(false),new GCMParameterSpec(128,iv));c.updateAAD(AAD);
        JSONObject plain=new JSONObject(new String(c.doFinal(ct),StandardCharsets.UTF_8));
        return new PairingTarget(plain.getString("origin"),plain.getString("token"));
    }
    void forget() throws Exception {
        if(!prefs.edit().remove(FIELD).commit())throw new IllegalStateException("Storage error");
        KeyStore ks=keyStore();if(ks.containsAlias(ALIAS))ks.deleteEntry(ALIAS);
    }
}
