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
 var privateReady by remember{mutableStateOf(false)}
 var privateEditing by remember{mutableStateOf(false)}
 var tokenDraft by remember{mutableStateOf("")}
 var tokenError by remember{mutableStateOf("")}
 LaunchedEffect(client){privateReady=client.privateSourceConfigured()}
 var editing by remember{mutableStateOf(false)}
 var draft by remember{mutableStateOf("")}
 var draftError by remember{mutableStateOf("")}
 var busy by remember{mutableStateOf(false)}
 var status by remember{mutableStateOf("")}
 var progress by remember{mutableStateOf<Float?>(null)}
 var staged by remember{mutableStateOf<AwgUpdateClientRc.VerifiedApk?>(null)}
 var installerOpened by remember{mutableStateOf(false)}
 var advanced by remember{mutableStateOf(false)}
 DisposableEffect(client){onDispose{if(!installerOpened)client.discard(staged)}}
 suspend fun openVerified(apk:AwgUpdateClientRc.VerifiedApk){
  client.verifyForInstall(apk)
  if(!client.canInstall()){
   status="Разрешите установку из Обходуса и нажмите «Установить»"
   ctx.startActivity(client.permissionSettings());return
  }
  ctx.startActivity(client.installIntent(apk))
  installerOpened=true
  status="Подтвердите установку в Android"
 }
 val importer=rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()){uri->
  if(uri!=null&&!busy){
   busy=true;status="Проверяем подписанный пакет…"
   scope.launch{
    try{
     if(!installerOpened)client.discard(staged);staged=null;installerOpened=false
     val apk=client.importBundle(uri){progress=it}
     staged=apk
     status="Подписанная версия ${apk.catalog.versionName} готова"
    }catch(cancel:CancellationException){throw cancel}catch(_:AwgUpdateContract.AlreadyCurrent){status="Этот пакет уже установлен"}catch(_:Exception){status="Пакет не прошёл проверку"}
    finally{busy=false;progress=null}
   }
  }
 }
 if(privateEditing)AlertDialog(
  onDismissRequest={tokenDraft="";privateEditing=false},
  title={Text("Закрытые обновления")},
  text={
   Column(verticalArrangement=Arrangement.spacedBy(8.dp)){
    Text("Один раз добавьте отдельный GitHub fine-grained token: только репозиторий obhodus-updates, Contents: Read-only. Не используйте основной токен.",style=MaterialTheme.typography.bodySmall)
    OutlinedTextField(value=tokenDraft,onValueChange={tokenDraft=it},label={Text("Токен только для чтения")},singleLine=true,
     visualTransformation=androidx.compose.ui.text.input.PasswordVisualTransformation())
    if(tokenError.isNotEmpty())Text(tokenError,color=scheme.error,style=MaterialTheme.typography.bodySmall)
   }
  },
  confirmButton={TextButton(onClick={
   val value=tokenDraft
   scope.launch{
    try{client.savePrivateReadToken(value);privateReady=client.privateSourceConfigured();tokenDraft="";privateEditing=false;status=if(privateReady)"Закрытый источник подключён"else"Закрытый источник отключён"}
    catch(cancel:CancellationException){throw cancel}catch(_:Exception){tokenError="Нужен отдельный fine-grained токен GitHub"}
   }
  }){Text("Сохранить")}},
  dismissButton={TextButton(onClick={tokenDraft="";privateEditing=false}){Text("Отмена")}}
 )
 if(editing)AlertDialog(
  onDismissRequest={editing=false},
  title={Text("Каталог обновлений")},
  text={
   Column(verticalArrangement=Arrangement.spacedBy(8.dp)){
    Text("Адрес закрытого каталога проверенных обновлений Обходуса.",style=MaterialTheme.typography.bodySmall)
    OutlinedTextField(value=draft,onValueChange={draft=it},label={Text("https://…/catalog.awg")},singleLine=true)
    if(draftError.isNotEmpty())Text(draftError,color=scheme.error,style=MaterialTheme.typography.bodySmall)
   }
  },
  confirmButton={TextButton(onClick={
   if(runCatching{client.saveCatalog(draft)}.isSuccess){endpoint=client.configuredCatalog();editing=false;status=if(endpoint.isEmpty())"Каталог отключён"else"Каталог сохранён"}
   else draftError="Введите HTTPS-адрес, заканчивающийся на catalog.awg"
  }){Text("Сохранить")}},
  dismissButton={TextButton(onClick={editing=false}){Text("Отмена")}}
 )
 TextButton(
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
     if(privateReady){
      status="Проверяем закрытые обновления…"
      val candidate=try{client.checkPrivateRelease()}catch(_:AwgUpdateContract.AlreadyCurrent){
       status=when{
        official==null->"Новых проверенных обновлений нет. Официальный релиз не проверен."
        official.tag==AwgEnginePinRc.TAG&&official.commit!=AwgEnginePinRc.ANDROID_COMMIT->"Изменились исходники текущего релиза. Требуется проверка."
        AwgUpdateContract.compareTag(official.tag,AwgEnginePinRc.TAG)>0->"Новая версия у разработчиков; сборка Обходуса ещё не готова"
        else->"Новых проверенных обновлений нет"
       }
       return@launch
      }
      if(official!=null&&official.tag==candidate.catalog.awgTag)require(official.commit==candidate.catalog.androidCommit)
      status="Загружаем Обходус ${candidate.catalog.versionName}…"
      if(!installerOpened)client.discard(staged);staged=null;installerOpened=false
      val apk=client.downloadPrivateRelease(candidate){progress=it}
      staged=apk
      status="Версия ${apk.catalog.versionName} готова к установке"
     }else if(endpoint.isEmpty()){
      status=latestInfo+". Каталог подписанных обновлений не подключён."
     }else{
      status="Проверяем каталог…"
      val catalog=try{client.checkCatalog(endpoint)}catch(_:AwgUpdateContract.AlreadyCurrent){
       status=when{
        official==null->"В каталоге нет новой версии. Официальный релиз не проверен."
        official.tag==AwgEnginePinRc.TAG&&official.commit!=AwgEnginePinRc.ANDROID_COMMIT->"Изменились исходники текущего релиза. Требуется проверка."
        AwgUpdateContract.compareTag(official.tag,AwgEnginePinRc.TAG)>0->"Новая версия у разработчиков; сборка Обходуса ещё не готова"
        else->"Новых проверенных обновлений нет"
       }
       return@launch
      }
      // A moved official tag is a trust error, never a silent upgrade.
      if(official!=null&&official.tag==catalog.catalog.awgTag)require(official.commit==catalog.catalog.androidCommit)
      status="Загружаем Обходус ${catalog.catalog.versionName} · AWG ${catalog.catalog.awgTag}…"
      if(!installerOpened)client.discard(staged);staged=null;installerOpened=false
      val apk=client.download(catalog){progress=it}
      staged=apk
      // The tap authorizes preparation; Android's own prompt authorizes installation.
      status="Версия ${apk.catalog.versionName} готова к установке"
     }
    }catch(cancel:CancellationException){throw cancel}catch(_:Exception){status="Не удалось получить проверенное обновление. Повторите попытку."}
    finally{busy=false;progress=null}
   }
  }, enabled=!busy,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(16.dp),
  colors=ButtonDefaults.textButtonColors(contentColor=scheme.onSurface)){
  Text(if(busy)"Проверяем…"else"Проверить обновления")
 }
 progress?.let{LinearProgressIndicator(progress={it.coerceIn(0f,1f)},modifier=Modifier.fillMaxWidth())}
 staged?.let{apk->
  FilledTonalButton(onClick={
   busy=true;scope.launch{
    try{openVerified(apk)}catch(cancel:CancellationException){throw cancel}catch(_:Exception){status="Не удалось открыть установку"}
    finally{busy=false}
   }
  },enabled=!busy,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),shape=RoundedCornerShape(16.dp)){
   Text("Установить Обходус ${apk.catalog.versionName}")
  }
 }
 TextButton(onClick={advanced=!advanced},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text(if(advanced)"Скрыть параметры обновлений"else"Параметры обновлений")}
 if(advanced){
  Text(if(privateReady)"Закрытые обновления подключены"else if(endpoint.isEmpty())"Источник не подключён"else"Источник подключён",style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
  TextButton(onClick={tokenDraft="";tokenError="";privateEditing=true},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text(if(privateReady)"Изменить закрытый источник"else"Подключить закрытые обновления")}
  TextButton(onClick={draft=endpoint;draftError="";editing=true},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text(if(endpoint.isEmpty())"Подключить каталог"else"Изменить источник")}
  TextButton(onClick={importer.launch(arrayOf("application/zip","application/octet-stream","*/*"))},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text("Установить из ZIP")}
 }
 if(status.isNotEmpty())Text(status,style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
}
