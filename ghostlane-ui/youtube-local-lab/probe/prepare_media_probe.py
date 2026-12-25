#!/usr/bin/env python3
"""One-shot Googlevideo media transport evidence during explicit strategy tests.
This does not prove rendered playback or absence of ads. No host logging.
"""
import sys,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
def edit(path,changes):
    s=path.read_text()
    for a,b in changes:
        assert s.count(a)==1,(str(path),a[:80],s.count(a))
        s=s.replace(a,b,1)
    path.write_text(s)
def apply(root,kotlin=None):
    for n in ('media_probe.c','media_probe.h'):shutil.copyfile(HERE/n,root/n)
    edit(root/'conev.h',[('    unsigned char obd_auth_stage, obd_auth_len;','    unsigned char obd_auth_stage, obd_auth_len, obd_media_target;')])
    edit(root/'proxy.c',[
        ('#include "socks_auth.h"','#include "socks_auth.h"\n#include "media_probe.h"'),
        ('        if (sn < n || wait) {\n            val->buff->offset += sn;','''        if(sn>0 && val->flag==FLAG_CONN && pair->obd_media_target && obhodus_wifi_live())obd_media_note((size_t)sn);
        if (sn < n || wait) {
            val->buff->offset += sn;'''),
        ('        if (sn < n || wait) {\n            if (sn < n) {','''        if(sn>0 && val->flag==FLAG_CONN && pair->obd_media_target && obhodus_wifi_live())obd_media_note((size_t)sn);
        if (sn < n || wait) {
            if (sn < n) {'''),
        ('            int offs = s5_get_addr(data, n, &addr, SOCK_DGRAM);','''            int offs = s5_get_addr(data, n, &addr, SOCK_DGRAM);'''),
        ('            if (!pair->addr.in.sin_port) {\n                LOG(LOG_S, "udp addr:', '''            if (!pair->addr.in.sin_port) {
                if(obd_media_probe_active()){
                    const struct s5_req *r=(const struct s5_req *)data;
                    val->obd_media_target=(r->atp==S_ATP_ID &&
                        obd_media_hostname(r->dst.id.domain,r->dst.id.len));
                }
                LOG(LOG_S, "udp addr:'''),
        ('            ns = send(pair->fd, data - offs, offs + n, 0);','''            ns = send(pair->fd, data - offs, offs + n, 0);
            if(ns>0 && pair->obd_media_target && obhodus_wifi_live())obd_media_note((size_t)n);'''),
        ('            if (s5e >= 0) {\n                return connect_hook(pool, val, dst, &on_connect);','''            if (s5e >= 0) {
                if(obd_media_probe_active())
                    val->obd_media_target=(r->atp==S_ATP_ID &&
                        obd_media_hostname(r->dst.id.domain,r->dst.id.len));
                return connect_hook(pool, val, dst, &on_connect);''')
    ])
    if kotlin is not None:
        edit(root/'dpi_jni.c',[
          ('#include "dpi_session.h"','#include "dpi_session.h"\n#include "media_probe.h"'),
          ('static jmethodID protect_id,ended_id;','static jmethodID protect_id,ended_id,media_id;'),
          ('static void clear_refs(JNIEnv *e){','''static void media_ready(void *unused,uint64_t bytes){
    (void)unused;
    JNIEnv *e=env_for_thread();if(!e||!controller||!media_id)return;
    (*e)->CallVoidMethod(e,controller,media_id,session_generation,(jlong)bytes);
    if((*e)->ExceptionCheck(e))(*e)->ExceptionClear(e);
}
static void clear_refs(JNIEnv *e){'''),
          ('svc=controller=NULL;protect_id=ended_id=NULL;','svc=controller=NULL;protect_id=ended_id=media_id=NULL;'),
          ('jintArray triplets,jint fake){','jintArray triplets,jint fake,jboolean probe){'),
          ('    if(!protect_id||!ended_id)goto fail;','''    media_id=(*e)->GetMethodID(e,ctrl,"onNativeDpiMedia","(JJ)V");
    if(!protect_id||!ended_id||!media_id)goto fail;'''),
          ('    result=dpi_session_start_program(&session,&wifi,u,p,&program,ended,NULL);','''    obd_media_probe_arm(probe==JNI_TRUE?media_ready:NULL,NULL);
    result=dpi_session_start_program(&session,&wifi,u,p,&program,ended,NULL);
    if(result<=0)obd_media_probe_cancel();'''),
          ('(void)e;(void)self;wifi_egress_revoke(&wifi);','(void)e;(void)self;obd_media_probe_cancel();wifi_egress_revoke(&wifi);'),
          ('    if(svc){dpi_session_stop(&session);clear_refs(e);}','    obd_media_probe_cancel();if(svc){dpi_session_stop(&session);clear_refs(e);}')
        ])
        edit(kotlin,[
          ('    private val onUnexpectedExit: (Long) -> Unit\n','    private val onUnexpectedExit: (Long) -> Unit,\n    private val onMediaTransport: (Long,Long) -> Unit = {_,_->}\n'),
          ('program:TypedDpiProgram=TypedDpiProgram.builtIn()): Endpoint?','program:TypedDpiProgram=TypedDpiProgram.builtIn(),probe:Boolean=false): Endpoint?'),
          ('program.nativeTriples(),program.udpFake)','program.nativeTriples(),program.udpFake,probe)'),
          ('    private external fun nativeStart','''    @Suppress("unused")
    private fun onNativeDpiMedia(token:Long,bytes:Long) {
        main.post {
            if(activeGeneration==token && generation.get()==token && bytes>=262144L)
                onMediaTransport(token,bytes)
        }
    }
    private external fun nativeStart'''),
          ('triplets:IntArray,udpFake:Int): Int','triplets:IntArray,udpFake:Int,probe:Boolean): Int')
        ])
    print("MEDIA TRANSPORT EVIDENCE SOURCE OVERLAY PASS")
if __name__=="__main__":
    assert len(sys.argv) in (2,3) and not sys.flags.optimize
    apply(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)==3 else None)
