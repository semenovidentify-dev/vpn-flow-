package org.olcbox.app.ui.activities

import android.content.Intent
import android.net.Uri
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
import org.olcbox.app.awgupdate.AwgUpdateFailure
import org.olcbox.app.awgupdate.AwgUpdateIssue
import org.olcbox.app.awgupdate.AwgUpdateDiagnostics
import java.io.IOException

/** One ordinary user action. The dedicated private repository is fixed in the
 * client; first-run read-only authorization is requested only when needed. */
@Composable
internal fun AwgUpdateSectionRc(){
 val ctx=LocalContext.current
 val client=remember(ctx){AwgUpdateClientRc(ctx)}
 val scope=rememberCoroutineScope()
 val scheme=MaterialTheme.colorScheme
 var sourceReady by remember{mutableStateOf<Boolean?>(null)}
 var editing by remember{mutableStateOf(false)}
 var tokenDraft by remember{mutableStateOf("")}
 var tokenError by remember{mutableStateOf("")}
 var busy by remember{mutableStateOf(false)}
 var status by remember{mutableStateOf("")}
 var progress by remember{mutableStateOf<Float?>(null)}
 var staged by remember{mutableStateOf<AwgUpdateClientRc.VerifiedApk?>(null)}
 var installerOpened by remember{mutableStateOf(false)}
 LaunchedEffect(client){sourceReady=client.privateSourceConfigured()}
 DisposableEffect(client){onDispose{if(!installerOpened)client.discard(staged)}}
 fun setup(){
  tokenDraft="";tokenError="";editing=true
 }
 suspend fun openVerified(apk:AwgUpdateClientRc.VerifiedApk){
  client.verifyForInstall(apk)
  if(!client.canInstall()){
   status="Разрешите установку из Обходуса и нажмите «Установить»"
   ctx.startActivity(client.permissionSettings());return
  }
  ctx.startActivity(client.installIntent(apk));installerOpened=true
  status="Подтвердите установку в Android"
 }
 suspend fun performCheck(){
  status="Проверяем обновления…";progress=null
  // A new check invalidates the previously displayed install offer. Do not
  // delete a file while Android's installer may still own its content URI.
  if(!installerOpened)client.discard(staged)
  staged=null;installerOpened=false
  try{
   val official=try{client.officialRelease()}catch(cancel:CancellationException){throw cancel}catch(_:Exception){null}
   val candidate=try{client.checkPrivateRelease()}catch(_:AwgUpdateContract.OlderCatalog){
    status=when{
     official!=null&&official.tag==AwgEnginePinRc.TAG&&official.commit!=AwgEnginePinRc.ANDROID_COMMIT->
      "Установлена более новая версия Обходуса. Исходники AmneziaWG требуют проверки."
     official!=null&&AwgUpdateContract.compareTag(official.tag,AwgEnginePinRc.TAG)>0->
      "Установлена более новая версия Обходуса. Новая AmneziaWG пока не готова для Обходуса."
     else->"Установлена более новая версия"
    }
    return
   }catch(_:AwgUpdateContract.AlreadyCurrent){
    status=when{
     official==null->"Новых проверенных обновлений нет"
     official.tag==AwgEnginePinRc.TAG&&official.commit!=AwgEnginePinRc.ANDROID_COMMIT->"Изменились исходники. Требуется проверка."
     AwgUpdateContract.compareTag(official.tag,AwgEnginePinRc.TAG)>0->"Новая версия AmneziaWG пока не готова для Обходуса"
     else->"Установлена актуальная версия"
    }
    return
   }
   if(official!=null&&official.tag==candidate.catalog.awgTag&&official.commit!=candidate.catalog.androidCommit)
    throw AwgUpdateFailure(AwgUpdateIssue.InvalidCatalog)
   status="Загружаем Обходус ${candidate.catalog.versionName}…"
   val apk=client.downloadPrivateRelease(candidate){progress=it}
   staged=apk
   status="Версия ${apk.catalog.versionName} готова к установке"
  }catch(cancel:CancellationException){throw cancel}
   catch(error:AwgUpdateFailure){
    status=AwgUpdateDiagnostics.message(error.issue)
    if(AwgUpdateDiagnostics.needsTokenReview(error.issue))sourceReady=false
    if(error.issue==AwgUpdateIssue.MissingToken||error.issue==AwgUpdateIssue.Unauthorized){
     setup();tokenError=status
    }
   }
   catch(_:AwgUpdateContract.InvalidSignature){status="Подпись каталога не прошла проверку. Установка заблокирована."}
   catch(_:AwgUpdateContract.CatalogExpired){status="Срок действия каталога обновлений истёк. Попробуйте позже."}
   catch(_:IOException){status="Нет связи с GitHub. Проверьте подключение и повторите."}
   catch(_:Exception){status="Не удалось проверить обновление. Установка заблокирована."}
  finally{busy=false;progress=null}
 }
 if(editing)AlertDialog(
  onDismissRequest={tokenDraft="";editing=false},
  title={Text("Доступ к обновлениям")},
  text={
   Column(verticalArrangement=Arrangement.spacedBy(8.dp)){
    Text("Подключите один раз токен GitHub только для чтения обновлений. Выберите репозиторий obhodus-updates, разрешение Contents: Read-only.",style=MaterialTheme.typography.bodySmall)
    TextButton(onClick={
     runCatching{ctx.startActivity(Intent(Intent.ACTION_VIEW,Uri.parse("https://github.com/settings/personal-access-tokens/new")))}
    },modifier=Modifier.fillMaxWidth()){Text("Создать токен GitHub")}
    OutlinedTextField(value=tokenDraft,onValueChange={tokenDraft=it},label={Text("Токен только для чтения")},singleLine=true,
     visualTransformation=androidx.compose.ui.text.input.PasswordVisualTransformation(),
     keyboardOptions=androidx.compose.foundation.text.KeyboardOptions(keyboardType=androidx.compose.ui.text.input.KeyboardType.Password))
    if(tokenError.isNotEmpty())Text(tokenError,color=scheme.error,style=MaterialTheme.typography.bodySmall)
   }
  },
  confirmButton={TextButton(enabled=tokenDraft.isNotBlank()&&!busy,onClick={
   val value=tokenDraft;busy=true
   scope.launch{
    try{
     client.savePrivateReadToken(value)
     sourceReady=client.privateSourceConfigured()
     require(sourceReady==true)
     tokenDraft="";editing=false
     performCheck()
    }catch(cancel:CancellationException){throw cancel}catch(_:Exception){tokenError="Нужен отдельный fine-grained токен GitHub";busy=false}
   }
  }){Text("Продолжить")}},
  dismissButton={TextButton(onClick={tokenDraft="";editing=false}){Text("Отмена")}}
 )
 TextButton(onClick={
  if(sourceReady!=true){setup()}
  else{busy=true;scope.launch{performCheck()}}
 },enabled=!busy&&sourceReady!=null,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp),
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
 if(status.isNotEmpty())Text(status,style=MaterialTheme.typography.bodySmall,color=scheme.onSurfaceVariant)
}
