#!/usr/bin/env python3
"""Apply after typed JNI and media probe overlays; preserve release-only JNI ABI."""
from pathlib import Path
import sys

def patch(path,changes):
    s=path.read_text()
    for a,b in changes:
        assert s.count(a)==1,(str(path),a,s.count(a))
        s=s.replace(a,b,1)
    path.write_text(s)

root=Path(sys.argv[1]); kotlin=Path(sys.argv[2]); rules=Path(sys.argv[3])
patch(kotlin,[
  ('import android.net.ConnectivityManager','import android.net.ConnectivityManager\nimport androidx.annotation.Keep\nimport org.olcbox.app.vpn.service.OlcboxVpnState'),
  ('internal class YoutubeDpiSession353(','@Keep\ninternal class YoutubeDpiSession353('),
  ('    private fun onNativeDpiEnded(token: Long)','    @Keep\n    private fun onNativeDpiEnded(token: Long)'),
  ('    private fun onNativeDpiMedia(token:Long,bytes:Long)','    @Keep\n    private fun onNativeDpiMedia(token:Long,bytes:Long)'),
  ('if(port<=0 || token!=generation.get() || !wifiValidated(network)) {','if(port<=0 || token!=generation.get() || !wifiValidated(network)) {\n                    if(port<=0)OlcboxVpnState.addLog("YouTube local engine: start rejected code=$port")'),
  ('} catch(_: LinkageError) {\n                activeGeneration=0L','} catch(error: LinkageError) {\n                OlcboxVpnState.addLog("YouTube local ABI: ${error.javaClass.simpleName}")\n                activeGeneration=0L'),
  ('} catch(_: RuntimeException) {\n                if(loaded','} catch(error: RuntimeException) {\n                OlcboxVpnState.addLog("YouTube local start: ${error.javaClass.simpleName}")\n                if(loaded'),
])
patch(root/'dpi_jni.c',[
  ('    jclass cls=(*e)->GetObjectClass(e,service),ctrl=(*e)->GetObjectClass(e,self);\n    if(!cls||!ctrl)goto fail;','    jclass cls=(*e)->GetObjectClass(e,service);\n    if(!cls||(*e)->ExceptionCheck(e))goto fail;\n    jclass ctrl=(*e)->GetObjectClass(e,self);\n    if(!ctrl||(*e)->ExceptionCheck(e))goto fail;'),
  ('    protect_id=(*e)->GetMethodID(e,cls,"protect","(I)Z");','    protect_id=(*e)->GetMethodID(e,cls,"protect","(I)Z");\n    if(!protect_id||(*e)->ExceptionCheck(e)){result=-21;goto fail;}'),
  ('    ended_id=(*e)->GetMethodID(e,ctrl,"onNativeDpiEnded","(J)V");','    ended_id=(*e)->GetMethodID(e,ctrl,"onNativeDpiEnded","(J)V");\n    if(!ended_id||(*e)->ExceptionCheck(e)){result=-22;goto fail;}'),
  ('    media_id=(*e)->GetMethodID(e,ctrl,"onNativeDpiMedia","(JJ)V");\n    if(!protect_id||!ended_id||!media_id)goto fail;','    media_id=(*e)->GetMethodID(e,ctrl,"onNativeDpiMedia","(JJ)V");\n    if(!media_id||(*e)->ExceptionCheck(e)){result=-23;goto fail;}'),
  ('    svc=(*e)->NewGlobalRef(e,service);controller=(*e)->NewGlobalRef(e,self);\n    if(!svc||!controller)goto fail;','    svc=(*e)->NewGlobalRef(e,service);\n    if(!svc||(*e)->ExceptionCheck(e))goto fail;\n    controller=(*e)->NewGlobalRef(e,self);\n    if(!controller||(*e)->ExceptionCheck(e))goto fail;'),
  ('    u=(*e)->GetStringUTFChars(e,username,NULL);p=(*e)->GetStringUTFChars(e,password,NULL);\n    if(!u||!p)goto fail;','    u=(*e)->GetStringUTFChars(e,username,NULL);\n    if(!u||(*e)->ExceptionCheck(e))goto fail;\n    p=(*e)->GetStringUTFChars(e,password,NULL);\n    if(!p||(*e)->ExceptionCheck(e))goto fail;'),
  ('fail:\n    if(u)','fail:\n    /* Clear lookup/allocation exceptions before more JNI work. Return a bounded error; never crash ART on a pending exception. */\n    if((*e)->ExceptionCheck(e)){(*e)->ExceptionClear(e);if(result==-1)result=-24;}\n    if(u)'),
])
s=rules.read_text(); marker='# Obhodus 354 JNI callbacks';assert marker not in s
rules.write_text(s+'\n'+marker+'\n-keep class org.olcbox.app.vpn.YoutubeDpiSession353 {\n    private void onNativeDpiEnded(long);\n    private void onNativeDpiMedia(long,long);\n    native <methods>;\n}\n')
print('OBHODUS_354_JNI_SOURCE_KEEP_AND_PENDING_EXCEPTION_GATES PASS')
