#!/usr/bin/env python3
"""Isolated HEV source overlay; preserve current disabled path and native run lock."""
import sys,hashlib,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
def edit(path,changes):
    s=path.read_text()
    for a,b in changes:
        assert s.count(a)==1,(str(path),a[:70],s.count(a))
        s=s.replace(a,b,1)
    path.write_text(s)
def apply(root):
    jni=root/'androidApp/src/main/jni'
    h=jni/'hev-socks5-tunnel/src'
    for line in (HERE/'hev-source.sha256').read_text().splitlines():
        sha,name=line.split('  ',1)
        assert hashlib.sha256((jni/name).read_bytes()).hexdigest()==sha,name
    for name in ('hev-obhodus-route.h','hev-obhodus-route.c'):
        assert not (h/name).exists()
        shutil.copyfile(HERE/name,h/name)
    edit(h/'hev-socks5-session.h',[
      ('#include "hev-list.h"','#include "hev-list.h"\n#include "hev-config.h"'),
      ('    HevSocks5Session *self;','    HevSocks5Session *self;\n    HevConfigServer *obhodus_server;'),
    ])
    edit(h/'hev-socks5-session.c',[
      ('    srv = hev_config_get_socks5_server ();','''    HevSocks5SessionData *data=(HevSocks5SessionData *)hev_socks5_session_get_node(self);
    srv=data->obhodus_server ? data->obhodus_server : hev_config_get_socks5_server ();'''),
      ('LOG_D ("%p socks5 client auth %s:%s", self, srv->user, srv->pass);','LOG_D ("%p socks5 client auth configured", self);'),
    ])
    edit(h/'hev-socks5-tunnel.c',[
      ('#include "hev-socks5-tunnel.h"','#include "hev-socks5-tunnel.h"\n#include "hev-obhodus-route.h"'),
      ('    tcp = hev_socks5_session_tcp_new (pcb, &mutex);','''    HevConfigServer *chosen=NULL;
    if (hev_obhodus_select_server(6,&pcb->remote_ip,pcb->remote_port,&pcb->local_ip,pcb->local_port,&chosen)==OBD_HOLD)
        return ERR_RST;
    tcp = hev_socks5_session_tcp_new (pcb, &mutex);'''),
      ('    stack_size = hev_config_get_misc_task_stack_size ();\n    task = hev_task_new (stack_size);\n    if (!task) {\n        hev_object_unref (HEV_OBJECT (tcp));','    tcp->data.obhodus_server=chosen;\n    stack_size = hev_config_get_misc_task_stack_size ();\n    task = hev_task_new (stack_size);\n    if (!task) {\n        hev_object_unref (HEV_OBJECT (tcp));'),
      ('static void\nudp_recv_handler (void *arg, struct udp_pcb *pcb, struct pbuf *p,','''static void
obd_hold_udp (void *arg, struct udp_pcb *pcb, struct pbuf *p, const ip_addr_t *addr, u16_t port)
{
    (void)arg;(void)addr;(void)port;
    if(p)pbuf_free(p);
    udp_recv(pcb,NULL,NULL);
    udp_remove(pcb);
}
static void
udp_recv_handler (void *arg, struct udp_pcb *pcb, struct pbuf *p,'''),
      ('    udp = hev_socks5_session_udp_new (pcb, &mutex);','''    /* lwIP pretend listener passes ORIGINAL DESTINATION as addr/port on its
     * first callback. It is not the remote source. Source is pcb->remote_ip. */
    HevConfigServer *chosen=NULL;
    if(hev_obhodus_select_server(17,&pcb->remote_ip,pcb->remote_port,addr,port,&chosen)==OBD_HOLD){
        udp_recv(pcb,obd_hold_udp,NULL);return;
    }
    udp = hev_socks5_session_udp_new (pcb, &mutex);'''),
      ('    stack_size = hev_config_get_misc_task_stack_size ();\n    task = hev_task_new (stack_size);\n    if (!task) {\n        hev_object_unref (HEV_OBJECT (udp));','    udp->data.obhodus_server=chosen;\n    stack_size = hev_config_get_misc_task_stack_size ();\n    task = hev_task_new (stack_size);\n    if (!task) {\n        hev_object_unref (HEV_OBJECT (udp));'),
    ])
    edit(jni/'olcbox_tun2socks_run.h',[
      ('#define OLCBOX_TUN2SOCKS_RUN_IN_PROGRESS (-100)','#define OLCBOX_TUN2SOCKS_RUN_IN_PROGRESS (-100)\ntypedef struct _HevObhodusRoutes HevObhodusRoutes;\nint olcbox_tun2socks_run_routed(const char *,int,HevObhodusRoutes *);'),
    ])
    edit(jni/'olcbox_tun2socks_run.c',[
      ('#include <stdatomic.h>','#include <stdatomic.h>\n#include <stddef.h>'),
      ('int olcbox_tun2socks_run(const char *config_path, int tun_fd)\n{','''extern void hev_obhodus_routes_set(HevObhodusRoutes *) __attribute__((weak));
int olcbox_tun2socks_run(const char *config_path, int tun_fd) {
    return olcbox_tun2socks_run_routed(config_path,tun_fd,NULL);
}
int olcbox_tun2socks_run_routed(const char *config_path, int tun_fd, HevObhodusRoutes *routes)
{'''),
      ('    int result = hev_socks5_tunnel_main_from_file(config_path, tun_fd);','''    if(routes && !hev_obhodus_routes_set){atomic_flag_clear(&run_in_progress);close(tun_fd);return -1;}
    if(hev_obhodus_routes_set)hev_obhodus_routes_set(routes);
    int result = hev_socks5_tunnel_main_from_file(config_path, tun_fd);
    if(hev_obhodus_routes_set)hev_obhodus_routes_set(NULL);'''),
    ])
    assert not (jni/'obhodus_youtube_route_jni.c').exists()
    shutil.copyfile(HERE/'obhodus_youtube_route_jni.c',jni/'obhodus_youtube_route_jni.c')
    # JNI wrapper includes lwIP headers transitively via the route header.
    mk=jni/'Android.mk'
    edit(mk,[('LOCAL_SRC_FILES := olcbox_tun2socks_jni.c olcbox_tun2socks_run.c','LOCAL_SRC_FILES := olcbox_tun2socks_jni.c olcbox_tun2socks_run.c obhodus_youtube_route_jni.c'),('LOCAL_C_INCLUDES := $(ROOT_PATH)/hev-socks5-tunnel/src','''LOCAL_C_INCLUDES := $(ROOT_PATH)/hev-socks5-tunnel/src \\
    $(ROOT_PATH)/hev-socks5-tunnel/third-part/lwip/src/include \\
    $(ROOT_PATH)/hev-socks5-tunnel/third-part/lwip/src/ports/include''')])
    print("HEV ORIGINAL 5-TUPLE ROUTE OVERLAY PASS")
if __name__=='__main__':
    assert len(sys.argv)==2 and not sys.flags.optimize
    apply(Path(sys.argv[1]))
