//go:build android && cgo

// SPDX-License-Identifier: Apache-2.0
#include <stdlib.h>
#include <stdint.h>
#include <jni.h>
#include "_cgo_export.h"

typedef struct {
 JavaVM *vm;
 jobject cb;
 jmethodID method;
} protect_binding;

// Called only while Go owns the binding; Go joins all engine work before
// returning this pointer from ObhStop. Do not retain a JNIEnv across threads.
int obh_protect(void *handle, int fd) {
 protect_binding *binding=(protect_binding*)handle;
 if (!binding || fd<0) return 0;
 JNIEnv *env=NULL;
 int didAttach=0;
 jint result=(*binding->vm)->GetEnv(binding->vm,(void**)&env,JNI_VERSION_1_6);
 if (result==JNI_EDETACHED) {
  if ((*binding->vm)->AttachCurrentThread(binding->vm,&env,NULL)!=JNI_OK) return 0;
  didAttach=1;
 } else if(result!=JNI_OK) return 0;
 jboolean accepted=(*env)->CallBooleanMethod(env,binding->cb,binding->method,(jint)fd);
 if ((*env)->ExceptionCheck(env)){
  (*env)->ExceptionClear(env); accepted=JNI_FALSE;
 }
 if(didAttach)(*binding->vm)->DetachCurrentThread(binding->vm);
 return accepted==JNI_TRUE;
}

static void release(JNIEnv *env,protect_binding *binding){
 if(!binding)return;
 if(binding->cb)(*env)->DeleteGlobalRef(env,binding->cb);
 free(binding);
}

JNIEXPORT jlong JNICALL Java_org_olcbox_app_awglab_AwgAndroidNative_nativeStart(
 JNIEnv *env,jclass cls,jstring uapi,jstring addresses,jstring dns,jint mtu,jstring user,jstring pass,jobject protector) {
 (void)cls;
 if(!uapi||!addresses||!dns||!user||!pass||!protector)return 0;
 protect_binding *binding=calloc(1,sizeof(*binding));if(!binding)return 0;
 if((*env)->GetJavaVM(env,&binding->vm)!=JNI_OK){free(binding);return 0;}
 binding->cb=(*env)->NewGlobalRef(env,protector);if(!binding->cb){release(env,binding);return 0;}
 jclass type=(*env)->GetObjectClass(env,protector);
 if(type==NULL){release(env,binding);return 0;}
 binding->method=(*env)->GetMethodID(env,type,"protect","(I)Z");
 (*env)->DeleteLocalRef(env,type);
 if(!binding->method){release(env,binding);return 0;}
 const char *args[5]={NULL,NULL,NULL,NULL,NULL};
 jstring strs[5]={uapi,addresses,dns,user,pass};
 uint64_t id=0;
 for(int i=0;i<5;i++){
  args[i]=(*env)->GetStringUTFChars(env,strs[i],NULL);
  if(!args[i])goto done;
 }
 id=ObhStart((char*)args[0],(char*)args[1],(char*)args[2],(int)mtu,(char*)args[3],(char*)args[4],binding);
done:
 for(int i=0;i<5;i++)if(args[i])(*env)->ReleaseStringUTFChars(env,strs[i],args[i]);
 if(!id)release(env,binding);
 return (jlong)id;
}
JNIEXPORT jint JNICALL Java_org_olcbox_app_awglab_AwgAndroidNative_nativePort(JNIEnv *env,jclass cls,jlong id){
 (void)env;(void)cls;return (jint)ObhPort((uint64_t)id);
}
JNIEXPORT jlong JNICALL Java_org_olcbox_app_awglab_AwgAndroidNative_nativeReceived(JNIEnv *env,jclass cls,jlong id){
 (void)env;(void)cls;return (jlong)ObhReceived((uint64_t)id);
}
JNIEXPORT void JNICALL Java_org_olcbox_app_awglab_AwgAndroidNative_nativeStop(JNIEnv *env,jclass cls,jlong id){
 (void)cls;release(env,(protect_binding*)ObhStop((uint64_t)id));
}
