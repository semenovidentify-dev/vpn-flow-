package org.olcbox.app.vpn

/** Optional route selector on the existing native HEV run; read-only snapshot
 * and at most one original-tuple UID query per connection. No polling.
 * Never re-use permission from a later network generation. */
internal class YoutubeHevRoute353 {
    external fun nativeRun(configPath:String,fd:Int,localPort:Int,
        localUser:String?,localPass:String?,forceUser:String?,forcePass:String?,classifier:Classifier):Int
    internal class Classifier(
        private val uid:YoutubeUidClassifier353,
        private val transitions:YoutubeTransition353,
        private val generation:Long,
        private val appOnly:Boolean,
        private val forceReady:Boolean
    ){
        @Suppress("unused")
        fun selectOriginalFlow(proto:Int,src:ByteArray,sport:Int,dst:ByteArray,dport:Int):Int{
            val state=transitions.read()
            if(state.generation!=generation || state.pending || state.appOnly!=appOnly)return 3
            val owner=if(appOnly)state.youtubeUid else uid.originalConnectionUid(proto,src,sport,dst,dport)
            return when(transitions.select(generation,owner,proto,dport,forceReady)){
                DpiFlow.Baseline->0;DpiFlow.LocalWifi->1;DpiFlow.Rtc->2;DpiFlow.Hold->3
            }
        }
    }
}
