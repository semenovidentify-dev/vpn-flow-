/* Android bridge: attaches the single native event-loop thread once, only while
 * running. Every remote fd is protected by the owning VpnService then bound by
 * the NDK to the exact Wi-Fi Network handle. */
#include <jni.h>
#include <pthread.h>
#include "dpi_session.h"
static JavaVM *vm;
static pthread_once_t tls_once=PTHREAD_ONCE_INIT;
static pthread_key_t tls_key;
static int tls_ok;
static pthread_mutex_t jni_gate=PTHREAD_MUTEX_INITIALIZER;
static struct wifi_egress wifi;
static struct dpi_session session;
static jobject svc,controller;
static jmethodID protect_id,ended_id;
static jlong session_generation;
static void detach(void *value){if(value && vm)(*vm)->DetachCurrentThread(vm);}
static void create_tls(void){tls_ok=(pthread_key_create(&tls_key,detach)==0);}
static JNIEnv *env_for_thread(void){
    if(!vm)return NULL;
    JNIEnv *env=NULL;
    jint rv=(*vm)->GetEnv(vm,(void **)&env,JNI_VERSION_1_6);
    if(rv==JNI_OK)return env;
    if(rv!=JNI_EDETACHED)return NULL;
    pthread_once(&tls_once,create_tls);if(!tls_ok)return NULL;
    if((*vm)->AttachCurrentThread(vm,&env,NULL)!=JNI_OK)return NULL;
    if(pthread_setspecific(tls_key,(void *)1)!=0){(*vm)->DetachCurrentThread(vm);return NULL;}
    return env;
}
static bool protect_socket(void *unused,int fd){
    (void)unused;
    JNIEnv *e=env_for_thread();if(!e || !svc)return false;
    jboolean ok=(*e)->CallBooleanMethod(e,svc,protect_id,(jint)fd);
    if((*e)->ExceptionCheck(e)){(*e)->ExceptionClear(e);return false;}
    return ok==JNI_TRUE;
}
static void ended(void *unused){
    (void)unused;
    JNIEnv *e=env_for_thread();if(!e||!controller)return;
    (*e)->CallVoidMethod(e,controller,ended_id,session_generation);
    if((*e)->ExceptionCheck(e))(*e)->ExceptionClear(e);
}
static void clear_refs(JNIEnv *e){
    if(svc)(*e)->DeleteGlobalRef(e,svc);
    if(controller)(*e)->DeleteGlobalRef(e,controller);
    svc=controller=NULL;protect_id=ended_id=NULL;
}
JNIEXPORT jint JNICALL Java_org_olcbox_app_vpn_YoutubeDpiSession353_nativeStart(
    JNIEnv *e,jobject self,jobject service,jlong handle,jlong generation,jstring username,jstring password){
    if(!service||!username||!password||handle==0)return -1;
    pthread_mutex_lock(&jni_gate);
    if(svc){pthread_mutex_unlock(&jni_gate);return -1;}
    jint result=-1;const char *u=NULL,*p=NULL;
    if((*e)->GetJavaVM(e,&vm)!=JNI_OK)goto fail;
    jclass cls=(*e)->GetObjectClass(e,service),ctrl=(*e)->GetObjectClass(e,self);
    if(!cls||!ctrl)goto fail;
    protect_id=(*e)->GetMethodID(e,cls,"protect","(I)Z");
    ended_id=(*e)->GetMethodID(e,ctrl,"onNativeDpiEnded","(J)V");
    if(!protect_id||!ended_id)goto fail;
    svc=(*e)->NewGlobalRef(e,service);controller=(*e)->NewGlobalRef(e,self);
    if(!svc||!controller)goto fail;
    u=(*e)->GetStringUTFChars(e,username,NULL);p=(*e)->GetStringUTFChars(e,password,NULL);
    if(!u||!p)goto fail;
    session_generation=generation;
    if(!wifi_egress_android_init(&wifi,(uint64_t)handle,NULL,protect_socket))goto fail;
    result=dpi_session_start_with_callback(&session,&wifi,u,p,ended,NULL);
fail:
    if(u)(*e)->ReleaseStringUTFChars(e,username,u);
    if(p)(*e)->ReleaseStringUTFChars(e,password,p);
    if(result<=0)clear_refs(e);
    pthread_mutex_unlock(&jni_gate);
    return result;
}
JNIEXPORT void JNICALL Java_org_olcbox_app_vpn_YoutubeDpiSession353_nativeRevoke(JNIEnv *e,jobject self){
    (void)e;(void)self;wifi_egress_revoke(&wifi);
}
JNIEXPORT void JNICALL Java_org_olcbox_app_vpn_YoutubeDpiSession353_nativeStop(JNIEnv *e,jobject self){
    (void)self;
    pthread_mutex_lock(&jni_gate);
    if(svc){dpi_session_stop(&session);clear_refs(e);}
    pthread_mutex_unlock(&jni_gate);
}
