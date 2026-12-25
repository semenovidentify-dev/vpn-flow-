#!/usr/bin/env python3
"""Stage exact MIT ByeDPI source with guarded DNS/socket and authenticated SOCKS.
This is a test-only engine adapter; no APK wiring or server changes.
"""
from pathlib import Path
import shutil,sys,hashlib
HERE=Path(__file__).resolve().parent
def edit(path,changes):
    source=path.read_text()
    for old,new in changes:
        assert source.count(old)==1,(path,old[:60],source.count(old))
        source=source.replace(old,new,1)
    path.write_text(source)
def stage(src,dst):
    assert not dst.exists()
    # Entire engine revision pinned by per-file git blob identities.
    manifest=(HERE/'upstream.sha256').read_text().splitlines()
    for line in manifest:
        sha,name=line.split('  ',1)
        assert hashlib.sha256((src/name).read_bytes()).hexdigest()==sha,name
    dst.mkdir()
    for line in manifest:
        _,name=line.split('  ',1)
        shutil.copyfile(src/name,dst/name)
    for name in ('wifi_egress.h','wifi_egress.c','socks_auth.h','socks_auth.c'):
        shutil.copyfile(HERE/name,dst/name)
    edit(dst/'conev.h',[
      ('    int fd;    \n','    int fd;\n    unsigned char obd_auth_stage, obd_auth_len;\n    unsigned char obd_auth_frame[100];\n'),
    ])
    edit(dst/'proxy.h',[
      ('int listen_socket(const union sockaddr_u *srv);','int listen_socket(const union sockaddr_u *srv);\nint obhodus_set_auth(const char *user,const char *pass);\nvoid obhodus_clear_auth(void);\nint obhodus_start_event_loop(int srvfd,int cancel_fd);'),
    ])
    edit(dst/'proxy.c',[
      ('#include "packets.h"','#include "packets.h"\n#include "wifi_egress.h"\n#include "socks_auth.h"'),
      ('if (getaddrinfo(host, 0, &hints, &res) || !res)', 'if (obhodus_wifi_resolve(host, 0, &hints, &res) || !res)'),
      ('if (socket_mod(sfd) < 0) {','if (obhodus_wifi_socket(sfd) < 0 || socket_mod(sfd) < 0) {'),
      ('        uniperror("bind");\n        return -1;\n    }\n    #ifdef __linux__','        uniperror("bind");\n        close(sfd);\n        return -1;\n    }\n    #ifdef __linux__'),
      ('static int on_accept(struct poolhd *pool, struct eval *val, int et)','''static struct obd_auth local_auth;
int obhodus_set_auth(const char *user,const char *pass) {
    return obd_auth_init(&local_auth,user,pass) ? 0 : -1;
}
void obhodus_clear_auth(void) { obd_auth_clear(&local_auth); }
/* Exact bounded reads: no blocking and no consumption of following requests.
 * Method negotiation requires RFC1929; pipelined and fragmented greetings work.
 * This lab deliberately denies UDP ASSOCIATE until its datagram peer is pinned. */
static int on_obd_auth(struct poolhd *pool, struct eval *val, int et)
{
    (void)pool;
    if (et & (POLLERR | POLLHUP | POLLRDHUP)) return -1;
    unsigned char *f=val->obd_auth_frame;
    for (;;) {
        unsigned need;
        switch (val->obd_auth_stage) {
            case 0: need=2; break;
            case 1: need=2+f[1]; break;
            case 2: need=2; break;
            case 3: need=3+OBD_USER_BYTES; break;
            case 4: need=3+OBD_USER_BYTES+OBD_PASS_BYTES; break;
            default:return -1;
        }
        if (need>sizeof(val->obd_auth_frame)) return -1;
        while (val->obd_auth_len<need) {
            ssize_t n=recv(val->fd,f+val->obd_auth_len,need-val->obd_auth_len,0);
            if (n<0 && (errno==EAGAIN || errno==EWOULDBLOCK)) return 0;
            if (n<=0) return -1;
            val->obd_auth_len+=(unsigned char)n;
        }
        if (val->obd_auth_stage==0) {
            if(f[0]!=5 || !f[1] || f[1]>sizeof(val->obd_auth_frame)-2) return -1;
            val->obd_auth_stage=1;
        } else if(val->obd_auth_stage==1) {
            bool method=false;
            for(unsigned i=2;i<need;i++) if(f[i]==2) method=true;
            unsigned char resp[2]={5,method&&local_auth.configured?2:255};
            if(send(val->fd,resp,2,MSG_NOSIGNAL)!=2 || resp[1]==255) return -1;
            val->obd_auth_len=0;val->obd_auth_stage=2;
        } else if(val->obd_auth_stage==2) {
            if(f[0]!=1 || f[1]!=OBD_USER_BYTES) return -1;
            val->obd_auth_stage=3;
        } else if(val->obd_auth_stage==3) {
            if(f[2+OBD_USER_BYTES]!=OBD_PASS_BYTES)return -1;
            val->obd_auth_stage=4;
        } else {
            bool ok=obd_auth_verify(&local_auth,f+2,OBD_USER_BYTES,f+3+OBD_USER_BYTES,OBD_PASS_BYTES);
            volatile unsigned char *wipe=f;
            for(unsigned i=0;i<sizeof(val->obd_auth_frame);i++)wipe[i]=0;
            unsigned char resp[2]={1,ok?0:1};
            if(send(val->fd,resp,2,MSG_NOSIGNAL)!=2 || !ok)return -1;
            val->flag=FLAG_S5;val->cb=&on_request;return 0;
        }
    }
}

static int on_accept(struct poolhd *pool, struct eval *val, int et)'''),
      ('add_event(pool, &on_request, c, POLLIN)','add_event(pool, &on_obd_auth, c, POLLIN)'),
      ('    case S_CMD_AUDP:', '    case S_CMD_AUDP:'), # replaced below by exact original indentation
    ][:-1]+[
      ('            if (params.udp) {\n                s5e = s5_get_addr','            if (0 && params.udp) {\n                s5e = s5_get_addr'),
      ('        #ifdef __linux__\n        if ((params.mode & MODE_TRANSPARENT) && transp_conn(pool, rval) < 0) {\n            if (!(params.mode & ~MODE_TRANSPARENT))\n                del_event(pool, rval);\n            continue;\n        }\n        #endif','        /* Lab: no TRANSPARENT protocol; access requires authentication. */'),
      ('    if ((params.mode & MODE_SOCKS5) && *buff->data == S_VER5) {','    if (val->flag != FLAG_S5 || params.mode != MODE_SOCKS5 || *buff->data != S_VER5) return -1;\n    if ((params.mode & MODE_SOCKS5) && *buff->data == S_VER5) {'),
      ('int start_event_loop(int srvfd)\n{\n    server_fd = srvfd;', '''static int on_obd_cancel(struct poolhd *pool, struct eval *val, int et) {
    (void)val;(void)et;pool->brk=1;return 0;
}
int obhodus_start_event_loop(int srvfd,int cancel_fd)
{
    if (!local_auth.configured || params.mode != MODE_SOCKS5) { close(srvfd); if(cancel_fd>=0)close(cancel_fd); return -1; }
    server_fd = srvfd;'''),
      ('init_pool(params.max_open * 2 + 1);','init_pool(params.max_open * 2 + 2);'),
      ('    if (!pool) {\n        close(srvfd);\n        return -1;\n    }','    if (!pool) { close(srvfd); if(cancel_fd>=0)close(cancel_fd); return -1; }'),
      ('        destroy_pool(pool);\n        close(srvfd);\n        return -1;','        destroy_pool(pool); close(srvfd); if(cancel_fd>=0)close(cancel_fd); return -1;'),
      ('    loop_event(pool);','    if(cancel_fd>=0 && !add_event(pool,&on_obd_cancel,cancel_fd,POLLIN)){ close(cancel_fd); destroy_pool(pool); return -1; }\n    loop_event(pool);'),
      ('int listen_socket(const union sockaddr_u *srv)','int start_event_loop(int srvfd) { return obhodus_start_event_loop(srvfd,-1); }\n\nint listen_socket(const union sockaddr_u *srv)'),
      ('    int srvfd = nb_socket(srv->sa.sa_family, SOCK_STREAM);','    if (srv->sa.sa_family != AF_INET || ntohl(srv->in.sin_addr.s_addr) != INADDR_LOOPBACK) return -1;\n    int srvfd = nb_socket(srv->sa.sa_family, SOCK_STREAM);'),
    ])
    edit(dst/'conev.c',[
      ('    close(val->fd);\n    val->fd = -1;','    volatile unsigned char *wipe=val->obd_auth_frame;\n    for(size_t i=0;i<sizeof(val->obd_auth_frame);i++)wipe[i]=0;\n    close(val->fd);\n    val->fd = -1;'),
    ])
    print('PINNED BYEDPI ADAPTER SOURCE PASS')
if __name__=='__main__':
    if len(sys.argv)!=3 or sys.flags.optimize:raise SystemExit('usage: prepare_byedpi.py upstream output')
    stage(Path(sys.argv[1]),Path(sys.argv[2]))
