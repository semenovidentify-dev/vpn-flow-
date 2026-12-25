#!/usr/bin/env python3
"""Preserve second native boundary and log bounded startup failures."""
from pathlib import Path
import sys
def patch(path, pairs):
    s=path.read_text()
    for a,b in pairs:
        assert s.count(a)==1,(str(path),a,s.count(a))
        s=s.replace(a,b,1)
    path.write_text(s)
route,kt,svc,rules=map(Path,sys.argv[1:])
patch(kt,[
    ('package org.olcbox.app.vpn','package org.olcbox.app.vpn\n\nimport androidx.annotation.Keep'),
    ('internal class YoutubeHevRoute353 {','@Keep\ninternal class YoutubeHevRoute353 {'),
    ('        fun selectOriginalFlow(','        @Keep\n        fun selectOriginalFlow('),
])
patch(route,[
    ('    if(!cl)goto fail;','    if(!cl||(*e)->ExceptionCheck(e)){result=-51;goto fail;}'),
    ('    if(!ctx.select)goto fail;','    if(!ctx.select||(*e)->ExceptionCheck(e)){result=-52;goto fail;}'),
    ('    ctx.src4=(*e)->NewByteArray(e,4);ctx.dst4=(*e)->NewByteArray(e,4);\n    ctx.src6=(*e)->NewByteArray(e,16);ctx.dst6=(*e)->NewByteArray(e,16);\n    if(!ctx.src4||!ctx.dst4||!ctx.src6||!ctx.dst6)goto fail;',
     '''    ctx.src4=(*e)->NewByteArray(e,4);if(!ctx.src4||(*e)->ExceptionCheck(e)){result=-53;goto fail;}
    ctx.dst4=(*e)->NewByteArray(e,4);if(!ctx.dst4||(*e)->ExceptionCheck(e)){result=-53;goto fail;}
    ctx.src6=(*e)->NewByteArray(e,16);if(!ctx.src6||(*e)->ExceptionCheck(e)){result=-53;goto fail;}
    ctx.dst6=(*e)->NewByteArray(e,16);if(!ctx.dst6||(*e)->ExceptionCheck(e)){result=-53;goto fail;}'''),
    ('    cfg=(*e)->GetStringUTFChars(e,path,NULL);\n    if(local_user)lu=(*e)->GetStringUTFChars(e,local_user,NULL);\n    if(local_pass)lp=(*e)->GetStringUTFChars(e,local_pass,NULL);\n    if(force_user)fu=(*e)->GetStringUTFChars(e,force_user,NULL);\n    if(force_pass)fp=(*e)->GetStringUTFChars(e,force_pass,NULL);\n    if(!cfg || (local_user&&!lu)||(local_pass&&!lp)||(force_user&&!fu)||(force_pass&&!fp))goto fail;',
     '''    cfg=(*e)->GetStringUTFChars(e,path,NULL);if(!cfg||(*e)->ExceptionCheck(e)){result=-54;goto fail;}
    if(local_user){lu=(*e)->GetStringUTFChars(e,local_user,NULL);if(!lu||(*e)->ExceptionCheck(e)){result=-54;goto fail;}}
    if(local_pass){lp=(*e)->GetStringUTFChars(e,local_pass,NULL);if(!lp||(*e)->ExceptionCheck(e)){result=-54;goto fail;}}
    if(force_user){fu=(*e)->GetStringUTFChars(e,force_user,NULL);if(!fu||(*e)->ExceptionCheck(e)){result=-54;goto fail;}}
    if(force_pass){fp=(*e)->GetStringUTFChars(e,force_pass,NULL);if(!fp||(*e)->ExceptionCheck(e)){result=-54;goto fail;}}'''),
    ('fail:\n    if(fd>=0)close(fd);','fail:\n    if((*e)->ExceptionCheck(e)){(*e)->ExceptionClear(e);if(result==-1)result=-55;}\n    if(fd>=0)close(fd);'),
    ('    (*e)->SetByteArrayRegion(e,a,0,sn,(const jbyte *)src);\n    (*e)->SetByteArrayRegion(e,b,0,dn,(const jbyte *)dst);',
     '    (*e)->SetByteArrayRegion(e,a,0,sn,(const jbyte *)src);\n    if((*e)->ExceptionCheck(e)){(*e)->ExceptionClear(e);return OBD_HOLD;}\n    (*e)->SetByteArrayRegion(e,b,0,dn,(const jbyte *)dst);'),
])
patch(svc,[
    ('        YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Starting)\n        if(!stopBridge()){',
     '        YoutubeExperimentControl353.mode(true,YoutubeExperimentControl353.Mode.Starting)\n        addLog("YouTube startup: preparing route")\n        if(!stopBridge()){'),
    ('        val target=runtime.transitions.target(ticket)\n        if(target==DpiTarget.WifiYoutubeOnly || target==DpiTarget.WifiWithRtc){',
     '        val target=runtime.transitions.target(ticket)\n        addLog("YouTube startup: target=$target")\n        if(target==DpiTarget.WifiYoutubeOnly || target==DpiTarget.WifiWithRtc){'),
    ('            if(upstream==null || !runtime.startLocal(ticket,upstream,program)){\n                runtime.transitions.localFailure(ticket)\n            }',
     '            if(upstream==null || !runtime.startLocal(ticket,upstream,program)){\n                addLog("YouTube startup: local engine unavailable")\n                runtime.transitions.localFailure(ticket)\n            }else addLog("YouTube startup: local engine ready")'),
    ('                    val result = if(routedClassifier!=null)\n                        YoutubeHevRoute353().nativeRun',
     '                    if(routedClassifier!=null)addLog("YouTube startup: entering routed bridge")\n                    val result = if(routedClassifier!=null)\n                        YoutubeHevRoute353().nativeRun'),
    ('                    } else {\n                        addLog("tun2socks stopped")\n                    }\n                } finally {',
     '''                    } else {
                        addLog("tun2socks stopped")
                    }
                } catch (error: LinkageError) {
                    if(routedClassifier==null)throw error
                    runCatching { ParcelFileDescriptor.adoptFd(nativeFd).close() }
                    addLog("YouTube routed bridge ABI: ${error.javaClass.simpleName}")
                } finally {''')
])
s=rules.read_text(); marker='# Obhodus 355 routed JNI callback';assert marker not in s
rules.write_text(s+'\n'+marker+'\n-keep class org.olcbox.app.vpn.YoutubeHevRoute353 { native <methods>; }\n-keep class org.olcbox.app.vpn.YoutubeHevRoute353$Classifier { int selectOriginalFlow(int,byte[],int,byte[],int); }\n')
print('OBHODUS_355_ROUTE_JNI_AND_STARTUP_LOG_GATES PASS')
