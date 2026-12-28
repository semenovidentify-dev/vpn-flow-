package org.olcbox.app.ui.activities

import android.content.Intent
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import kotlinx.coroutines.CancellationException
import org.olcbox.app.awgupdate.AwgEnginePinRc
import org.olcbox.app.awgupdate.AwgUpdateClientRc
import org.olcbox.app.awgupdate.AwgUpdateContract

/** Existing Obhodus surface, typography and 16dp button footprint. Manual
 * action only; no background update loop, downloaded .so, or private token. */
@Composable
internal fun AwgUpdateSectionRc(){
 val ctx=LocalContext.current
 val client=remember(ctx){AwgUpdateClientRc(ctx)}
 val scope=rememberCoroutineScope()
 val scheme=MaterialTheme.colorScheme
 var endpoint by remember{mutableStateOf(client.configuredCatalog())}
 var editing by remember{mutableStateOf(false)}
 var draft by remember{mutableStateOf("")}
 var draftError by remember{mutableStateOf("")}
 var busy by remember{mutableStateOf(false)}
 var status by remember{mutableStateOf("")}
 var progress by remember{mutableStateOf<Float?>(null)}
 var staged by remember{mutableStateOf<AwgUpdateClientRc.VerifiedApk?>(null)}
 suspend fun openVerified(apk:AwgUpdateClientRc.VerifiedApk){
  client.verifyForInstall(apk)
  if(!client.canInstall()){
   status="Разрешите установку из Обходуса и нажмите «Установить»"
   ctx.startActivity(client.permissionSettings());return
  }
  ctx.startActivity(client.installIntent(apk))
  status="Подтвердите установку в Android"
 }
 val importer=rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()){uri->
  if(uri!=null&&!busy){
   busy=true;status="Проверяем подписанный пакет…"
   scope.launch{
    try{
     client.discard(staged);staged=null
     val apk=client.importBundle(uri){progress=it}
     staged=apk
     status="Подписанная версия ${apk.catalog.versionName} готова"
    }catch(cancel:CancellationException){throw cancel}catch(_:Exception){status="Пакет отклонён: подпись, версия или контрольная сумма не совпадает"}
    finally{busy=false;progress=null}
   }
  }
 }
 if(editing)AlertDialog(
  onDismissRequest={editing=false},
  title={Text("Каталог обновлений")},
  text={
   Column(verticalArrangement=Arrangement.spacedBy(8.dp)){
    Text("HTTPS-адрес вашего каталога подписанных APK. Токены GitHub не нужны.",style=MaterialTheme.typography.bodySmall)
    OutlinedTextField(value=draft,onValueChange={draft=it},label={Text("https://…/catalog.awg")},singleLine=true)
    if(draftError.isNotEmpty())Text(draftError,color=scheme.error,style=MaterialTheme.typography.bodySmall)
   }
  },
  confirmButton={TextButton(onClick={
   if(runCatching{client.saveCatalog(draft)}.isSuccess){endpoint=client.configuredCatalog();editing=false;status=if(endpoint.isEmpty())"Каталог отключён"else"Каталог сохранён"}
   else draftError="Нужен корректный HTTPS-адрес catalog.awg без токена"
  }){Text("Сохранить")}},
  dismissButton={TextButton(onClick={editing=false}){Text("Отмена")}}
 )
 FilledTonalButton(
  onClick={
   busy=true;status="Проверяем обновления…";progress=null
   scope.launch{
    try{
     val official=try{client.officialRelease()}catch(cancel:CancellationException){throw cancel}catch(_:Exception){null}
     val latestInfo=when{
      official==null->"Не удалось проверить официальный релиз"
      AwgUpdateContract.compareTag(official.tag,AwgEnginePinRc.TAG)>0->"У разработчиков: ${official.tag}"
      official.tag==AwgEnginePinRc.TAG&&official.commit!=AwgEnginePinRc.ANDROID_COMMIT->"Изменился официальный тег; обновление требует проверки"
      AwgUpdateContract.compareTag(official.tag,AwgEnginePinRc.TAG)<0->"Установленная версия новее текущего официального релиза"
      else->"Официальная версия актуальна"
     }
     if(endpoint.isEmpty()){
      status=latestInfo+". Каталог подписанных обновлений не подключён."
     }else{
      status="Проверяем каталог…"
      val catalog=try{client.checkCatalog(endpoint)}catch(_:AwgUpdateContract.AlreadyCurrent){
       status=if(official!=null&&AwgUpdateContract.compareTag(official.tag,AwgEnginePinRc.TAG)>0)
        "Новая версия у разработчиков; проверенная сборка ещё не готова"else"Уже установлена актуальная проверенная версия"
       return@launch
      }
      // A moved official tag is a trust error, never a silent upgrade.
      if(official!=null&&official.tag==catalog.catalog.awgTag)require(official.commit==catalog.catalog.androidCommit)
      status="Загружаем Обходус ${catalog.catalog.versionName} · AWG ${catalog.catalog.awgTag}…"
      client.discard(staged);staged=null
      val apk=client.download(catalog){progress=it}
      staged=apk
      // The tap authorizes preparation; Android's own prompt authorizes installation.
      openVerified(apk)
     }
    }catch(_:Exception){status="Подписанный каталог или APK не принят. Проверьте адрес, подпись и версию."}
    finally{busy=false;progress=null}
   }
  }, enabled=!busy,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(16.dp),
  colors=ButtonDefaults.filledTonalButtonColors(containerColor=scheme.surfaceContainerHighest,contentColor=scheme.onSurface)){
  Text(if(busy)"Проверяем…"else"Обновить Amnezia")
 }
 progress?.let{LinearProgressIndicator(progress={it.coerceIn(0f,1f)},modifier=Modifier.fillMaxWidth())}
 staged?.let{apk->
  FilledTonalButton(onClick={
   busy=true;scope.launch{
    try{openVerified(apk)}catch(_:Exception){status="APK не принят"}
    finally{busy=false}
   }
  },enabled=!busy,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(16.dp)){
   Text("Установить ${apk.catalog.versionName}")
  }
 }
 Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){
  TextButton(onClick={draft=endpoint;draftError="";editing=true},enabled=!busy){Text(if(endpoint.isEmpty())"Подключить каталог"else"Каталог")}
  TextButton(onClick={importer.launch(arrayOf("application/zip","application/octet-stream","*/*"))},enabled=!busy){Text("Импорт ZIP")}
 }
 if(status.isNotEmpty())Text(status,style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
}
