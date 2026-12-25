package org.olcbox.app.vpn

/**
 * One optional route selector installed on the SAME HEV run, not another TUN.
 * No object is created on the disabled path. No network lookups per packet.
 * This adapter is not yet attached to the service; the forced RTC endpoint
 * must only be supplied after authenticated core support is proven.
 */
internal class YoutubeHevRoute353 {
    // Must run in the existing NativeTunnelRun thread.
    external fun nativeRun(configPath: String, fd: Int, localPort: Int,
                           localUser: String?, localPass: String?,
                           forceUser: String?, forcePass: String?, classifier: Classifier): Int

    internal class Classifier(
        private val uid: YoutubeUidClassifier353,
        private val snapshot: () -> DpiInputs,
        private val appOnlyTun: Boolean,
        private val forcedRtcVerified: Boolean
    ) {
        // Keep this descriptor in R8 when wired to APK, called by JNI.
        @Suppress("unused")
        fun selectOriginalFlow(proto: Int, src: ByteArray, sport: Int, dst: ByteArray, dport: Int): Int {
            val i=snapshot()
            if(!i.enabled)return 0
            val owner=if(appOnlyTun)i.youtubeUid else uid.originalConnectionUid(proto,src,sport,dst,dport)
            return when(YoutubeLocalPolicy.route(i,owner)){
                DpiFlow.Baseline -> 0
                DpiFlow.LocalWifi -> if(proto==6)1 else if(i.rtcAllowed && i.rtcReady && forcedRtcVerified)2 else 3
                DpiFlow.Rtc -> if(forcedRtcVerified)2 else 3
                DpiFlow.Hold -> 3
            }
        }
    }
}
