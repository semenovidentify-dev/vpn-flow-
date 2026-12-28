package org.olcbox.app.ui.activities

import android.app.Activity
import android.content.Intent
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.net.VpnService
import android.os.Handler
import android.os.Looper
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.olcbox.app.ui.features.home.HomeRoute362
import org.olcbox.app.ui.features.home.HomeRoutesState362
import org.olcbox.app.ui.features.home.ObhodusPhase
import org.olcbox.app.vpn.service.OlcboxVpnActions
import org.olcbox.app.vpn.service.engine.AwgControlLab
import org.olcbox.app.vpn.service.engine.AwgLabBackendAccess

@Composable
internal fun rememberHomeRoutes362(onConfigureWifi:()->Unit):HomeRoutesState362 {
    val context=LocalContext.current
    val wifiState by AwgControlLab.state.collectAsState()
    val lteState by AwgControlLab.rtcState.collectAsState()
    var profile by remember { mutableStateOf<Boolean?>(null) }
    var networks by remember { mutableStateOf(false to false) }
    var pending by rememberSaveable { mutableStateOf<Boolean?>(null) }
    LaunchedEffect(Unit){
        profile=withContext(Dispatchers.IO){
            runCatching { AwgLabBackendAccess.backend?.hasProfile(context)==true }.getOrDefault(false)
        }
    }
    DisposableEffect(context){
        val cm=context.getSystemService(ConnectivityManager::class.java)
        val handler=Handler(Looper.getMainLooper())
        var alive=true
        fun refresh(){
            if(alive)networks=AwgControlLab.correctPhysicalNetwork(context,false) to AwgControlLab.correctPhysicalNetwork(context,true)
        }
        val cb=object:ConnectivityManager.NetworkCallback(){
            override fun onAvailable(network:Network){handler.post{refresh()}}
            override fun onLost(network:Network){handler.post{refresh()}}
            override fun onCapabilitiesChanged(network:Network,caps:NetworkCapabilities){handler.post{refresh()}}
        }
        val registered=runCatching{
            checkNotNull(cm).registerNetworkCallback(NetworkRequest.Builder()
                .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                .addCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN).build(),cb)
            true
        }.getOrDefault(false)
        refresh()
        onDispose {
            alive=false
            if(registered)runCatching{cm?.unregisterNetworkCallback(cb)}
        }
    }
    fun message(text:String){Toast.makeText(context,text,Toast.LENGTH_SHORT).show()}
    fun start(wifi:Boolean){
        if(!AwgControlLab.request(context,if(wifi)AwgControlLab.START else AwgControlLab.START_RTC_LTE))
            message("Не удалось начать подключение")
    }
    val consent=rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()){ result->
        val wifi=pending;pending=null
        if(wifi!=null&&result.resultCode==Activity.RESULT_OK)start(wifi)
        else if(wifi!=null)message("Разрешение VPN не получено")
    }
    fun action(wifi:Boolean){
        if(pending!=null)return
        val current=if(wifi)AwgControlLab.state.value else AwgControlLab.rtcState.value
        if(current==AwgControlLab.State.Active||current==AwgControlLab.State.Starting||current==AwgControlLab.State.Held){
            runCatching{context.startService(Intent().apply{
                setClassName(context.packageName,OlcboxVpnActions.SERVICE_CLASS_NAME)
                action=OlcboxVpnActions.ACTION_STOP_VPN
            })}.onFailure{message("Не удалось отключить")}
            return
        }
        if(!AwgControlLab.correctPhysicalNetwork(context,wifi)){
            message(if(wifi)"Подключитесь к Wi-Fi" else "Подключитесь к LTE")
            return
        }
        if(wifi&&profile!=true){onConfigureWifi();return}
        val ask=VpnService.prepare(context)
        if(ask!=null){pending=wifi;consent.launch(ask)}else start(wifi)
    }
    fun phase(state:AwgControlLab.State):ObhodusPhase=when(state){
        AwgControlLab.State.Active->ObhodusPhase.Connected
        AwgControlLab.State.Starting->ObhodusPhase.Connecting
        AwgControlLab.State.Held->ObhodusPhase.Failed
        else->ObhodusPhase.Disconnected
    }
    return HomeRoutesState362(
        HomeRoute362(phase(lteState),networks.first,{action(false)}),
        HomeRoute362(phase(wifiState),networks.second,{action(true)}),
        profile,onConfigureWifi
    )
}
