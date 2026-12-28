#!/usr/bin/env python3
"""Preserve original native HEV routed ABI; add explicit authenticated alternate
SOCKS endpoint for AWG forced traffic. Never direct unknown-UID traffic."""
import pathlib,sys
root=pathlib.Path(sys.argv[1])/"androidApp/src/main/jni"
h=root/"hev-socks5-tunnel/src"
def edit(p,old,new):
 s=p.read_text()
 if s.count(old)!=1:raise SystemExit(f"unsafe HEV source anchor {p}: {s.count(old)} {old[:90]}")
 p.write_text(s.replace(old,new,1))
edit(h/"hev-obhodus-route-api.h","OBD_HOLD=3","OBD_HOLD=3, OBD_FORCE_ALT=4")
edit(h/"hev-obhodus-route-api.h","    unsigned short local_port;","    unsigned short local_port;\n    unsigned short force_port; // 0 preserves existing RTC endpoint")
edit(h/"hev-obhodus-route.c","        r->force.user=r->force_user;r->force.pass=r->force_pass;",'''        r->force.user=r->force_user;r->force.pass=r->force_pass;
        if(r->force_port){
            memset(r->force.addr,0,sizeof(r->force.addr));memcpy(r->force.addr,"127.0.0.1",10);
            r->force.port=r->force_port;r->force.mark=0;r->force.pipeline=0;
            r->force.udp_in_udp=1;memset(r->force.udp_addr,0,sizeof(r->force.udp_addr));
        }''')
edit(h/"hev-obhodus-route.c","*server=&r->force;return OBD_FORCE_RTC;","*server=&r->force;return r->force_port?OBD_FORCE_ALT:OBD_FORCE_RTC;")
edit(h/"hev-socks5-tunnel.c","    if(route==OBD_LOCAL){","    if(route==OBD_LOCAL || route==OBD_FORCE_ALT){")
p=root/"obhodus_youtube_route_jni.c"
edit(p,'''JNIEXPORT jint JNICALL Java_org_olcbox_app_vpn_YoutubeHevRoute353_nativeRun(
 JNIEnv *e,jobject self,jstring path,jint fd,jint local_port,jstring local_user,jstring local_pass,jstring force_user,jstring force_pass,jobject classifier){''','''static jint route_run(JNIEnv *e,jobject self,jstring path,jint fd,jint local_port,
 jstring local_user,jstring local_pass,jint force_port,jstring force_user,jstring force_pass,jobject classifier){''')
edit(p,"if(!path||!classifier||local_port<0||local_port>65535)","if(!path||!classifier||local_port<0||local_port>65535||force_port<0||force_port>65535||(force_port&&(!force_user||!force_pass)))")
edit(p,".local_user=lu,.local_pass=lp,.force_user=fu,.force_pass=fp}",".local_user=lu,.local_pass=lp,.force_port=(unsigned short)force_port,.force_user=fu,.force_pass=fp}")
with p.open("a") as out:out.write("""
JNIEXPORT jint JNICALL Java_org_olcbox_app_vpn_YoutubeHevRoute353_nativeRun(
 JNIEnv *e,jobject self,jstring path,jint fd,jint local_port,jstring local_user,jstring local_pass,jstring force_user,jstring force_pass,jobject classifier){
 return route_run(e,self,path,fd,local_port,local_user,local_pass,0,force_user,force_pass,classifier);
}
JNIEXPORT jint JNICALL Java_org_olcbox_app_vpn_YoutubeHevRoute353_nativeRunAwg(
 JNIEnv *e,jobject self,jstring path,jint fd,jint local_port,jstring local_user,jstring local_pass,jint force_port,jstring force_user,jstring force_pass,jobject classifier){
 if(force_port<1024||force_port>65535||force_port==local_port){close(fd);return -1;}
 return route_run(e,self,path,fd,local_port,local_user,local_pass,force_port,force_user,force_pass,classifier);
}
""")
print("AWG_FORCE_ROUTE_NATIVE_HEV_PATCH_PASS")
