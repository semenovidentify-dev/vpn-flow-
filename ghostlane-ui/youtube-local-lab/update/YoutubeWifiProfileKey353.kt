package org.olcbox.app.vpn

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.wifi.WifiInfo
import android.util.Base64
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import java.security.SecureRandom

/** Optional existing Wi-Fi identity only; no location/nearby permission or
 * scan. Android generally redacts SSID/BSSID without permission. In that case
 * a per-install generic fallback profile may be reused on Wi-Fi but is never
 * represented as a network-specific measurement. No identifiers exported. */
internal object YoutubeWifiProfileKey353 {
    private const val PREFS="obhodus_youtube_strategy_key"
    private const val KEY="hmac"
    fun key(context:Context,network:Network,create:Boolean):String? {
        val cm=context.getSystemService(ConnectivityManager::class.java)
        val cap=cm.getNetworkCapabilities(network)?:return null
        if(!cap.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) ||
           !cap.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN) ||
           !cap.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED))return null
        val prefs=context.getSharedPreferences(PREFS,Context.MODE_PRIVATE)
        val original=prefs.getString(KEY,null)
        val bytes=if(original==null) {
            if(!create)return null
            val key=ByteArray(32).also{SecureRandom().nextBytes(it)}
            if(!prefs.edit().putString(KEY,Base64.encodeToString(key,Base64.NO_WRAP)).commit()){
                key.fill(0);return null
            };key
        }else runCatching{Base64.decode(original,Base64.NO_WRAP)}.getOrNull()?.takeIf{it.size==32}?:return null
        try {
            val info=cap.transportInfo as? WifiInfo
            @Suppress("DEPRECATION")
            val ssid=info?.ssid?.takeIf{it.isNotBlank() && it!="<unknown ssid>"}
            @Suppress("DEPRECATION")
            val bssid=info?.bssid?.takeIf{it.isNotBlank() && it!="02:00:00:00:00:00"}
            val identity=if(ssid!=null) "ssid:$ssid" else if(bssid!=null)"bssid:$bssid" else "unidentified-wifi-fallback-v1"
            val mac=Mac.getInstance("HmacSHA256")
            mac.init(SecretKeySpec(bytes,"HmacSHA256"))
            return mac.doFinal(identity.toByteArray(Charsets.UTF_8)).joinToString(""){"%02x".format(it.toInt() and 255)}
        }finally{bytes.fill(0)}
    }
}
