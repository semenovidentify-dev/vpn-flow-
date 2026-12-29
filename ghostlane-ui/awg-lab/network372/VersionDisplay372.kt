package org.olcbox.app.ui.activities

/** Values from the installed package and the verified build's packaged pin manifest. */
internal data class AwgBuildPin372(
    val androidTag:String, val androidCommit:String, val goTag:String, val goCommit:String, val goSum:String
)
internal data class InstalledVersionDisplay372(val appVersionName:String?, val appVersionCode:Long?, val awgGoTag:String?) {
    val appVersionText:String get()=appVersionName ?: "версия неизвестна"
    val appLabel:String get()="Обходус · $appVersionText"
    val awgLabel:String get()="AmneziaWG · ${awgGoTag?.removePrefix("v") ?: "версия неизвестна"}"
    val panelLabel:String get()="$appLabel · $awgLabel"
}
internal object VersionDisplay372 {
    private val tag=Regex("v[0-9]{1,6}\\.[0-9]{1,6}\\.[0-9]{1,9}")
    private val commit=Regex("[0-9a-f]{40}")
    private val sum=Regex("h1:[A-Za-z0-9+/]{43}=")
    private fun valid(p:AwgBuildPin372)=tag.matches(p.androidTag)&&tag.matches(p.goTag)&&
        commit.matches(p.androidCommit)&&commit.matches(p.goCommit)&&sum.matches(p.goSum)
    fun fromInstalled(appVersionName:String?,appVersionCode:Long?,manifest:AwgBuildPin372?,
                      generated:AwgBuildPin372?,packagedNative:Boolean):InstalledVersionDisplay372 {
        val name=appVersionName?.takeIf{it.isNotBlank()&&it.length<=100&&it.none(Char::isISOControl)}
        val code=appVersionCode?.takeIf{it>0}
        val awg=manifest?.takeIf { packagedNative && generated==it && valid(it) }?.goTag
        // The Go module is the actual AmneziaWG transport; the official Android
        // wrapper tag can differ. The RTC ghostlane version is not an AWG version.
        return InstalledVersionDisplay372(name,code,awg)
    }
}
