package org.olcbox.app.ui.activities

import android.app.Activity
import android.net.VpnService
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import org.olcbox.app.ui.theme.ObhodusLime
import org.olcbox.app.ui.theme.ObhodusInk
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.olcbox.app.vpn.service.engine.AwgControlLab
import org.olcbox.app.vpn.service.engine.AwgLabBackendAccess
import org.olcbox.app.vpn.service.OlcboxVpnActions
import org.olcbox.app.vpn.service.OlcboxVpnState
import org.olcbox.app.vpn.VpnStatus
import java.net.HttpURLConnection
import java.net.URL
import java.io.ByteArrayOutputStream

private const val AWG_PIN="v3.1.20260814"

private fun java.io.InputStream.readBoundedLab(limit:Int):ByteArray {
 val out=ByteArrayOutputStream(); val buf=ByteArray(4096)
 try{while(true){val n=read(buf);if(n<0)break;if(n==0)continue;require(out.size()+n<=limit);out.write(buf,0,n)}
 return out.toByteArray()}finally{buf.fill(0)}
}
/** An ordinary manual version check, never a download or execution of native code. */
private fun checkOfficialAwgReleaseLab():String {
 val conn=URL("https://api.github.com/repos/amnezia-vpn/amneziawg-android/releases/latest").openConnection() as HttpURLConnection
 conn.connectTimeout=6000;conn.readTimeout=6000
 conn.instanceFollowRedirects=false
 conn.setRequestProperty("Accept","application/vnd.github+json")
 try{
  require(conn.responseCode==200)
  val obj=conn.inputStream.use{org.json.JSONObject(it.readBoundedLab(128*1024).toString(Charsets.UTF_8))}
  require(!obj.getBoolean("draft")&&!obj.getBoolean("prerelease"))
  val tag=obj.getString("tag_name")
  require(tag.matches(Regex("v[0-9.]{3,30}")))
  return if(tag==AWG_PIN) "Установлена актуальная проверенная версия"
   else "У разработчиков вышла $tag. Требуется проверенная сборка Обходуса."
 }finally{conn.disconnect()}
}

@Composable
internal fun AwgSettingsCardLab(){
 val ctx=LocalContext.current
 val scope=rememberCoroutineScope()
 val scheme=MaterialTheme.colorScheme
 val state by AwgControlLab.state.collectAsState()
 val vpnStatus by OlcboxVpnState.status.collectAsState()
 var profile by remember{mutableStateOf(false)}
 var busy by remember{mutableStateOf(false)}
 var message by remember{mutableStateOf("")}
 val canEdit=state==AwgControlLab.State.Off && vpnStatus !is VpnStatus.Connecting&&vpnStatus !is VpnStatus.Reconnecting
 LaunchedEffect(Unit){profile=withContext(Dispatchers.IO){AwgLabBackendAccess.backend?.hasProfile(ctx)==true}}
 val import=rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()){uri->
   if(uri!=null&&canEdit&&!busy){
    busy=true;scope.launch{
     val ok=withContext(Dispatchers.IO){runCatching{
      val data=checkNotNull(ctx.contentResolver.openInputStream(uri)).use{it.readBoundedLab(64*1024)}
      try{checkNotNull(AwgLabBackendAccess.backend).importProfile(ctx,data)}finally{data.fill(0)}
      true
     }.getOrDefault(false)}
     profile=withContext(Dispatchers.IO){AwgLabBackendAccess.backend?.hasProfile(ctx)==true}
     message=if(ok)"Профиль сохранён" else "Профиль не подходит. Нужен файл .conf AmneziaWG с одним сервером."
     busy=false
    }
   }
 }
 fun requestStart(){if(!AwgControlLab.request(ctx,AwgControlLab.START))message="Подключение не начато"}
 val consent=rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()){result->
  if(result.resultCode==Activity.RESULT_OK)requestStart()else message="Разрешение VPN не получено"
 }
 Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(scheme.surfaceContainerLow).padding(14.dp),
    verticalArrangement=Arrangement.spacedBy(8.dp)){
  Text("AmneziaWG", style=MaterialTheme.typography.titleMedium.copy(fontWeight=FontWeight.SemiBold),color=scheme.onSurface)
  Text("Wi-Fi · версия движка $AWG_PIN",style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
  val status=when(state){
   AwgControlLab.State.Off->if(profile)"Профиль готов"else"Добавьте профиль .conf"
   AwgControlLab.State.Starting->"Подключаем…"
   AwgControlLab.State.Active->"Подключено"
   AwgControlLab.State.Held->"Подключение не подтверждено"
   AwgControlLab.State.Unavailable->"Недоступно"
  }
  Text(status,style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
  if(!profile&&!busy)Text("Файл .conf AmneziaWG с одним сервером. Другие протоколы Amnezia не поддерживаются.",style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
  val active=state==AwgControlLab.State.Active||state==AwgControlLab.State.Starting||state==AwgControlLab.State.Held
  if(active||profile) FilledTonalButton(onClick={
   if(active){
    val i=android.content.Intent().apply{setClassName(ctx.packageName,OlcboxVpnActions.SERVICE_CLASS_NAME);action=OlcboxVpnActions.ACTION_STOP_VPN}
    runCatching{ctx.startService(i)}.onFailure{message="Не удалось отключить"}
   }else if(!AwgControlLab.correctPhysicalNetwork(ctx,true)){
    message="Подключитесь к Wi-Fi"
   }else{
    val ask=VpnService.prepare(ctx)
    if(ask!=null)consent.launch(ask)else requestStart()
   }
  }, enabled=!busy&&(active||profile),modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(16.dp),
   colors=ButtonDefaults.filledTonalButtonColors(containerColor=ObhodusLime,contentColor=ObhodusInk)){
   Text(if(active)"Отключить Wi-Fi"else"Разблокировать Wi-Fi")
  }
  FilledTonalButton(onClick={import.launch(arrayOf("application/octet-stream","text/plain","application/x-wireguard-profile","*/*"))},
   enabled=canEdit&&!busy,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(16.dp),
   colors=ButtonDefaults.filledTonalButtonColors(containerColor=if(profile)scheme.surfaceContainerHighest else ObhodusLime,contentColor=if(profile)scheme.onSurface else ObhodusInk)){
   Text(if(profile)"Заменить профиль"else"Добавить профиль")
  }
  FilledTonalButton(onClick={
   busy=true;scope.launch{
    message=withContext(Dispatchers.IO){runCatching{checkOfficialAwgReleaseLab()}.getOrDefault("Не удалось проверить обновление")}
    busy=false
   }
  }, enabled=!busy,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(16.dp),
   colors=ButtonDefaults.filledTonalButtonColors(containerColor=scheme.surfaceContainerHighest,contentColor=scheme.onSurface)){
   Text("Проверить обновление Amnezia")
  }
  if(message.isNotEmpty())Text(message,style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
  Text("Маршрутизация и список приложений общие с Обходусом. Режим YouTube на этом транспорте пока не доступен.",
    style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
 }
}
