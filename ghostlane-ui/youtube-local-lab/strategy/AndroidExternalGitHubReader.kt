package org.olcbox.app.vpn

import android.os.SystemClock
import android.util.JsonReader
import android.util.JsonToken
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.InputStreamReader
import java.net.URI
import java.nio.charset.CodingErrorAction
import java.nio.charset.StandardCharsets
import javax.net.ssl.HttpsURLConnection

/**
 * Construct only after explicit Update strategies click, on ordinary app network
 * (no protected bypass sockets). Caller runs IO off main and cancels on Wi-Fi loss.
 * No token, redirect, retries, downloads, observer, timer or WakeLock.
 */
internal class AndroidExternalGitHubReader(
    private val isStillAllowed: () -> Boolean,
    private val deadline: Long = SystemClock.elapsedRealtime()+30_000L
) : ExternalBoundedJsonReader {
    private fun remaining(): Int {
        check(isStillAllowed())
        val ms=deadline-SystemClock.elapsedRealtime()
        check(ms>0)
        return minOf(ms,5000L).toInt().coerceAtLeast(1)
    }
    override fun getObject(url:String,maxBytes:Int): Map<String,Any?> {
        require(maxBytes in 1..131072)
        val uri=URI(url)
        require(uri.scheme=="https" && uri.host=="api.github.com" && uri.port==-1 && uri.userInfo==null && uri.fragment==null)
        // The adapter provides fixed paths. Defense in depth: no arbitrary GitHub endpoints.
        val root="/repos/romanvht/ByeByeDPI/"
        require(uri.path.startsWith(root))
        val tail=uri.path.removePrefix(root)
        require(tail=="releases/latest" || Regex("git/ref/tags/v\\.?(0|[1-9][0-9]{0,3})\\.(0|[1-9][0-9]{0,3})\\.(0|[1-9][0-9]{0,3})").matches(tail) ||
            Regex("git/tags/[0-9a-f]{40}").matches(tail) ||
            (tail=="contents/"+YoutubeExternalStrategySource.PATH && Regex("ref=[0-9a-f]{40}").matches(uri.rawQuery.orEmpty())))
        val conn=uri.toURL().openConnection() as HttpsURLConnection
        conn.instanceFollowRedirects=false
        conn.useCaches=false
        conn.requestMethod="GET"
        conn.setRequestProperty("Accept","application/vnd.github+json")
        conn.setRequestProperty("User-Agent","Obhodus strategy reader")
        conn.setRequestProperty("X-GitHub-Api-Version","2022-11-28")
        conn.connectTimeout=remaining()
        conn.readTimeout=remaining()
        try {
            check(conn.responseCode==200)
            val len=conn.contentLengthLong
            require(len<=maxBytes)
            val bytes=conn.inputStream.use { input ->
                val out=ByteArrayOutputStream(minOf(maxBytes,4096))
                val buf=ByteArray(4096)
                while(true){
                    remaining()
                    val n=input.read(buf)
                    if(n<0)break
                    require(n>0 && out.size()+n<=maxBytes)
                    out.write(buf,0,n)
                }
                out.toByteArray()
            }
            remaining()
            val decoder=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT)
            JsonReader(InputStreamReader(ByteArrayInputStream(bytes),decoder)).use { r ->
                r.isLenient=false
                var nodes=0
                fun read(depth:Int):Any? {
                    require(depth<=16 && ++nodes<=16384)
                    return when(r.peek()){
                        JsonToken.BEGIN_OBJECT -> {
                            val m=LinkedHashMap<String,Any?>();r.beginObject()
                            while(r.hasNext()){
                                val name=r.nextName();require(!m.containsKey(name))
                                m[name]=read(depth+1)
                            };r.endObject();m
                        }
                        JsonToken.BEGIN_ARRAY -> {
                            val a=ArrayList<Any?>();r.beginArray()
                            while(r.hasNext())a.add(read(depth+1));r.endArray();a
                        }
                        JsonToken.STRING -> r.nextString()
                        JsonToken.NUMBER -> {
                            val n=r.nextString()
                            require(Regex("-?(0|[1-9][0-9]*)(\\.[0-9]+)?([eE][+-]?[0-9]+)?").matches(n))
                            n.toLongOrNull()?:n.toDouble().also{require(it.isFinite())}
                        }
                        JsonToken.BOOLEAN -> r.nextBoolean()
                        JsonToken.NULL -> { r.nextNull();null }
                        else -> error("Invalid JSON")
                    }
                }
                val result=read(0)
                require(r.peek()==JsonToken.END_DOCUMENT)
                @Suppress("UNCHECKED_CAST")
                return result as? Map<String,Any?> ?: error("Invalid GitHub response")
            }
        }finally{conn.disconnect()}
    }
}
