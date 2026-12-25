#include <jni.h>
#include <unistd.h>
#include <string.h>
#include "hev-obhodus-route-api.h"
#include "olcbox_tun2socks_run.h"
/* The HEV task scheduler uses this native thread, not a second Android service.
 * Arrays allocated once per routed native run; no allocation in C per packet. */
struct RouteCtx {
    JNIEnv *env;
    jobject classifier;
    jmethodID select;
    jbyteArray src4,dst4,src6,dst6;
};
static int select_flow(void *owner,int proto,const uint8_t *src,int sn,uint16_t sport,const uint8_t *dst,int dn,uint16_t dport){
    struct RouteCtx *c=owner;
    JNIEnv *e=c->env;
    jbyteArray a=sn==4?c->src4:c->src6,b=dn==4?c->dst4:c->dst6;
    if((sn!=4&&sn!=16)||(dn!=4&&dn!=16))return OBD_HOLD;
    (*e)->SetByteArrayRegion(e,a,0,sn,(const jbyte *)src);
    (*e)->SetByteArrayRegion(e,b,0,dn,(const jbyte *)dst);
    if((*e)->ExceptionCheck(e)){(*e)->ExceptionClear(e);return OBD_HOLD;}
    jint r=(*e)->CallIntMethod(e,c->classifier,c->select,(jint)proto,a,(jint)sport,b,(jint)dport);
    if((*e)->ExceptionCheck(e)){(*e)->ExceptionClear(e);return OBD_HOLD;}
    return (r>=OBD_BASELINE&&r<=OBD_HOLD)?r:OBD_HOLD;
}
JNIEXPORT jint JNICALL Java_org_olcbox_app_vpn_YoutubeHevRoute353_nativeRun(
 JNIEnv *e,jobject self,jstring path,jint fd,jint local_port,jstring local_user,jstring local_pass,jstring force_user,jstring force_pass,jobject classifier){
    (void)self;
    if(!path||!classifier||local_port<0||local_port>65535){close(fd);return -1;}
    struct RouteCtx ctx={.env=e,.classifier=classifier};
    jint result=-1;const char *cfg=NULL,*lu=NULL,*lp=NULL,*fu=NULL,*fp=NULL;
    jclass cl=(*e)->GetObjectClass(e,classifier);
    if(!cl)goto fail;
    ctx.select=(*e)->GetMethodID(e,cl,"selectOriginalFlow","(I[BI[BI)I");
    if(!ctx.select)goto fail;
    ctx.src4=(*e)->NewByteArray(e,4);ctx.dst4=(*e)->NewByteArray(e,4);
    ctx.src6=(*e)->NewByteArray(e,16);ctx.dst6=(*e)->NewByteArray(e,16);
    if(!ctx.src4||!ctx.dst4||!ctx.src6||!ctx.dst6)goto fail;
    cfg=(*e)->GetStringUTFChars(e,path,NULL);
    if(local_user)lu=(*e)->GetStringUTFChars(e,local_user,NULL);
    if(local_pass)lp=(*e)->GetStringUTFChars(e,local_pass,NULL);
    if(force_user)fu=(*e)->GetStringUTFChars(e,force_user,NULL);
    if(force_pass)fp=(*e)->GetStringUTFChars(e,force_pass,NULL);
    if(!cfg || (local_user&&!lu)||(local_pass&&!lp)||(force_user&&!fu)||(force_pass&&!fp))goto fail;
    HevObhodusRoutes routes={.select=select_flow,.owner=&ctx,.local_port=(unsigned short)local_port,
        .local_user=lu,.local_pass=lp,.force_user=fu,.force_pass=fp};
    result=olcbox_tun2socks_run_routed(cfg,fd,&routes);fd=-1;
fail:
    if(fd>=0)close(fd);
    if(cfg)(*e)->ReleaseStringUTFChars(e,path,cfg);
    if(lu)(*e)->ReleaseStringUTFChars(e,local_user,lu);
    if(lp)(*e)->ReleaseStringUTFChars(e,local_pass,lp);
    if(fu)(*e)->ReleaseStringUTFChars(e,force_user,fu);
    if(fp)(*e)->ReleaseStringUTFChars(e,force_pass,fp);
    return result;
}
