#!/usr/bin/env python3
"""Lab-only HEV UDP source-port pinning. Requires stage2 route overlay.
Only selected local YouTube UDP/443, never baseline or forced RTC.
"""
import sys,hashlib
from pathlib import Path
from prepare_pinned_udp import edit
def apply(root):
    h=root/'androidApp/src/main/jni/hev-socks5-tunnel/src'
    core=h/'core/src'
    # The core sources are checked against the exact upstream git blob identity.
    for rel,sha in [('hev-socks5-client-udp.c','06957455453f354ad7197d315a614279d2138688'),('hev-socks5-client-udp.h','44a7409c52bc7ad4f72d6717307cc1980ec66ab5'),('hev-socks5-client.c','0a706be3e7a69a6b94eaa93273cf0014205a7e5f')]:
        raw=(core/rel).read_bytes()
        assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==sha,rel
    edit(core/'hev-socks5-client-udp.h',[
      ('    int fd;','    int fd;\n    int obhodus_pin_loopback;')
    ])
    edit(core/'hev-socks5-client-udp.c',[
      ('#include <string.h>','#include <string.h>\n#include <arpa/inet.h>'),
      ('    family = hev_socks5_get_addr_family (HEV_SOCKS5 (base));','''    HevSocks5ClientUDP *self = HEV_SOCKS5_CLIENT_UDP(base);
    if(self->obhodus_pin_loopback){
        const unsigned char ipv4[4]={127,0,0,1};
        struct sockaddr_in6 local={0};
        socklen_t len=sizeof(local);
        local.sin6_family=AF_INET6;
        local.sin6_addr.s6_addr[10]=0xff;local.sin6_addr.s6_addr[11]=0xff;
        memcpy(local.sin6_addr.s6_addr+12,ipv4,4);
        if(HEV_SOCKS5(base)->type!=HEV_SOCKS5_TYPE_UDP_IN_UDP || self->fd>=0)return NULL;
        int fd=hev_socks5_socket(SOCK_DGRAM);
        if(fd<0)return NULL;
        if(bind(fd,(struct sockaddr *)&local,sizeof(local))<0 ||
           getsockname(fd,(struct sockaddr *)&local,&len)<0 || !local.sin6_port){
            hev_task_del_fd(hev_task_self(),fd);close(fd);return NULL;
        }
        addr=hev_malloc0(7);
        if(!addr){hev_task_del_fd(hev_task_self(),fd);close(fd);return NULL;}
        addr->atype=HEV_SOCKS5_ADDR_TYPE_IPV4;
        memcpy(addr->ipv4.addr,ipv4,4);
        addr->ipv4.port=local.sin6_port;
        self->fd=fd; // retained through the successful ASSOCIATE response
        return addr;
    }
    family = hev_socks5_get_addr_family (HEV_SOCKS5 (base));'''),
      ('    addr_family = hev_socks5_get_addr_family (HEV_SOCKS5 (self));','''    if(self->obhodus_pin_loopback){
        const unsigned char ipv4[4]={127,0,0,1};
        if(self->fd<0 || addr->atype!=HEV_SOCKS5_ADDR_TYPE_IPV4 ||
           memcmp(addr->ipv4.addr,ipv4,4) || !addr->ipv4.port)return -1;
        memset(&saddr,0,sizeof(saddr));
        saddr.sin6_family=AF_INET6;saddr.sin6_port=addr->ipv4.port;
        saddr.sin6_addr.s6_addr[10]=0xff;saddr.sin6_addr.s6_addr[11]=0xff;
        memcpy(saddr.sin6_addr.s6_addr+12,ipv4,4);
        if(hev_task_io_socket_connect(self->fd,(struct sockaddr *)&saddr,sizeof(saddr),task_io_yielder,self)<0)return -1;
        HEV_SOCKS5(self)->udp_associated=1;
        return 0;
    }
    addr_family = hev_socks5_get_addr_family (HEV_SOCKS5 (self));'''),
      ('    self->fd = -1;','    self->fd = -1;\n    self->obhodus_pin_loopback=0;'),
    ])
    edit(core/'hev-socks5-client.c',[
      ('    addr = klass->get_upstream_addr (self);','    addr = klass->get_upstream_addr (self);\n    if(!addr)return -1;'),
      ('        LOG_I ("%p socks5 client req.atype %u", self, addr->atype);\n        return -1;','        LOG_I ("%p socks5 client req.atype %u", self, addr->atype);\n        hev_free(addr);return -1;'),
      ('        LOG_I ("%p socks5 client write request", self);\n        return -1;','        LOG_I ("%p socks5 client write request", self);\n        hev_free(addr);return -1;')
    ])
    edit(h/'hev-obhodus-route.c',[
      ('r->local.mark=0;r->local.pipeline=0;','r->local.mark=0;r->local.pipeline=0;r->local.udp_in_udp=1;memset(r->local.udp_addr,0,sizeof(r->local.udp_addr));'),
      ('choice==OBD_LOCAL && proto==6 &&','choice==OBD_LOCAL && (proto==6 || (proto==17 && dport==443)) &&'),
    ])
    edit(h/'hev-socks5-tunnel.c',[
      ('    if(hev_obhodus_select_server(17,&pcb->remote_ip,pcb->remote_port,addr,port,&chosen)==OBD_HOLD){','    int route=hev_obhodus_select_server(17,&pcb->remote_ip,pcb->remote_port,addr,port,&chosen);\n    if(route==OBD_HOLD){'),
      ('    udp->data.obhodus_server=chosen;','''    udp->data.obhodus_server=chosen;
    if(route==OBD_LOCAL){
        HEV_SOCKS5(udp)->type=HEV_SOCKS5_TYPE_UDP_IN_UDP;
        udp->base.obhodus_pin_loopback=1;
    }'''),
    ])
    edit(h/'hev-socks5-session-udp.c',[
      ('    srv = hev_config_get_socks5_server ();\n    mark = srv->mark;', '''    HevSocks5SessionUDP *session=HEV_SOCKS5_SESSION_UDP(self);
    srv=session->data.obhodus_server ? session->data.obhodus_server : hev_config_get_socks5_server();
    mark = srv->mark;'''),
      ('    HevConfigServer *srv = hev_config_get_socks5_server ();\n    HevSocks5ClientClass *ckptr;', '''    HevSocks5SessionUDP *session=HEV_SOCKS5_SESSION_UDP(base);
    HevConfigServer *srv=session->data.obhodus_server ? session->data.obhodus_server : hev_config_get_socks5_server();
    HevSocks5ClientClass *ckptr;'''),
      ('    if (srv->udp_in_udp && srv->udp_addr[0]) {','    if (!session->base.obhodus_pin_loopback && srv->udp_in_udp && srv->udp_addr[0]) {'),
    ])
    print("HEV PINNED LOCAL UDP PEER OVERLAY PASS")
if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    apply(Path(sys.argv[1]))
