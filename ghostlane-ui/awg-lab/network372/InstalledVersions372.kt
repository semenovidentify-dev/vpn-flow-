package org.olcbox.app.ui.activities

import android.content.Context
import android.os.Build
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import org.json.JSONObject
import org.olcbox.app.awgupdate.AwgEnginePinRc
import java.util.zip.ZipFile

/** Local installed APK information only: no network request and no native engine start. */
@Suppress("DEPRECATION")
internal fun readInstalledVersions372(context:Context):InstalledVersionDisplay372 {
    val app=context.applicationContext
    val info=runCatching { app.packageManager.getPackageInfo(app.packageName,0) }.getOrNull()
    val code=info?.let { if(Build.VERSION.SDK_INT>=28) it.longVersionCode else it.versionCode.toLong() }
    val generated=AwgBuildPin372(AwgEnginePinRc.TAG,AwgEnginePinRc.ANDROID_COMMIT,
        AwgEnginePinRc.GO_TAG,AwgEnginePinRc.GO_COMMIT,AwgEnginePinRc.GO_SUM)
    val manifest=runCatching {
        // Bounded packaged metadata written from the same verified pins as the build.
        val raw=app.assets.open("third_party/verified-awg-pins.json").use { input ->
            val bytes=ByteArray(16*1024+1);var used=0
            while(used<bytes.size){val n=input.read(bytes,used,bytes.size-used);if(n<0)break;if(n==0)continue;used+=n}
            require(used<bytes.size)
            String(bytes,0,used,Charsets.UTF_8)
        }
        val json=JSONObject(raw);val android=json.getJSONObject("android");val go=json.getJSONObject("go")
        require(android.getString("repository")=="amnezia-vpn/amneziawg-android")
        require(go.getString("repository")=="amnezia-vpn/amneziawg-go")
        require(go.getString("module")=="github.com/amnezia-vpn/amneziawg-go/v3")
        AwgBuildPin372(android.getString("tag"),android.getString("commit"),go.getString("tag"),go.getString("commit"),go.getString("sum"))
    }.getOrNull()
    // Confirm that the installed signed APK (or ABI split) actually embeds AWG,
    // not merely metadata from a UI-only test build. Native extraction needn't occur.
    val packagedNative=runCatching {
        val paths=listOf(app.applicationInfo.sourceDir)+app.applicationInfo.splitSourceDirs.orEmpty().toList()
        paths.any { path -> runCatching { ZipFile(path).use { apk ->
            Build.SUPPORTED_ABIS.any { abi -> apk.getEntry("lib/$abi/libobhodus_awg_lab.so")!=null }
        } }.getOrDefault(false) }
    }.getOrDefault(false)
    return VersionDisplay372.fromInstalled(info?.versionName,code,manifest,generated,packagedNative)
}

@Composable
internal fun rememberInstalledVersions372():InstalledVersionDisplay372 {
    val app=LocalContext.current.applicationContext
    return remember(app){readInstalledVersions372(app)}
}
