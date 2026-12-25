#!/usr/bin/env python3
"""Lab-only second overlay: authenticated UDP with an explicitly pinned localhost peer.
Never enables UDP in the shipped app; must pass HEV integration and physical tests first.
"""
from pathlib import Path
import sys
def edit(path, replacements):
    s=path.read_text()
    for a,b in replacements:
        assert s.count(a)==1,(str(path),a[:80],s.count(a))
        s=s.replace(a,b,1)
    path.write_text(s)
def apply(root):
    edit(root/'proxy.c', [
        ('if (n < o)  {','if (o < S_SIZE_MIN || n < o)  {'),
        ('    union sockaddr_u addr = *dst;\n    \n    int ufd = remote_sock', '''    /* The authenticated HEV peer must announce its already-bound local
     * UDP source port. Never learn a sender from an unauthenticated first datagram. */
    if(dst->sa.sa_family!=AF_INET || !dst->in.sin_port ||
       ntohl(dst->in.sin_addr.s_addr)!=INADDR_LOOPBACK ||
       val->addr.sa.sa_family!=AF_INET ||
       !addr_equ(dst,&val->addr)) return -1;
    union sockaddr_u addr = *dst;
    int ufd = remote_sock'''),
        ('        uniperror("getsockname");\n        return -1;\n    }\n    addr.in.sin_port = 0;', '        uniperror("getsockname");\n        del_event(pool,pair);\n        return -1;\n    }\n    addr.in.sin_port = 0;'),
        ('    struct eval *client = add_event(pool, &on_udp_tunnel, cfd, POLLIN);',
         '''    if(connect(cfd,&dst->sa,SA_SIZE(dst))<0){
        del_event(pool,pair); close(cfd); return -1;
    }
    struct eval *client = add_event(pool, &on_udp_tunnel, cfd, POLLIN);'''),
        ('    client->addr = val->addr;\n    client->addr.in.sin_port = 0;', '    client->addr = *dst;'),
        ('    if (send(val->fd, (char *)&s5r, len, 0) < 0)', '    if (send(val->fd, (char *)&s5r, len, MSG_NOSIGNAL) != len)'),
        ('int on_udp_tunnel(struct poolhd *pool, struct eval *val, int et)\n{', 'int on_udp_tunnel(struct poolhd *pool, struct eval *val, int et)\n{\n    if(!obhodus_wifi_live()) return -1;'),
        ('    do {\n        socklen_t asz = sizeof(addr);', '    unsigned budget=32;\n    do {\n        if(!obhodus_wifi_live()) return -1;\n        socklen_t asz = sizeof(addr);'),
        ('recvfrom(val->fd, data, data_len, 0, &addr.sa, &asz)', 'recvfrom(val->fd, data, data_len, MSG_TRUNC, &addr.sa, &asz)'),
        ('        val->recv_count += n;', '        if((size_t)n>data_len) continue;\n        val->recv_count += n;'),
        ('''            if (!val->addr.in.sin_port) {
                if (!addr_equ(&addr, &val->addr)) {
                    return 0;
                }
                if (connect(val->fd, &addr.sa, SA_SIZE(&addr)) < 0) {
                    uniperror("connect");
                    return -1;
                }
                val->addr = addr;
            }
            if (*(data + 2) != 0) { // frag''',
         '''            if(!val->addr.in.sin_port || addr.sa.sa_family!=AF_INET ||
               addr.in.sin_port!=val->addr.in.sin_port || !addr_equ(&addr,&val->addr)) continue;
            if(n<S_SIZE_MIN || data[0] || data[1] || data[2]) { // reserved/frag'''),
        ('''            if (!pair->addr.in.sin_port) {
                if (params.baddr.sa.sa_family == AF_INET6) {
                    map_fix(&addr, 6);
                }
                if (params.baddr.sa.sa_family != addr.sa.sa_family) {
                    return -1;
                }''',
         '''            if (params.baddr.sa.sa_family == AF_INET6) map_fix(&addr, 6);
            if(!addr.in.sin_port || params.baddr.sa.sa_family != addr.sa.sa_family) continue;
            if (pair->addr.in.sin_port &&
                (pair->addr.in.sin_port!=addr.in.sin_port ||
                 pair->addr.sa.sa_family!=addr.sa.sa_family ||
                 !addr_equ(&addr,&pair->addr))) continue;
            if (!pair->addr.in.sin_port) {'''),
        ('    } while(1);\n    return 0;\n}\n\n\nstatic int save_buffer','    } while(--budget);\n    return 0;\n}\n\n\nstatic int save_buffer'),
        ('            if (0 && params.udp) {\n                s5e = s5_get_addr',
         '            if (params.udp && r->atp==S_ATP_I4 && n==S_SIZE_I4) {\n                s5e = s5_get_addr'),
    ])
    edit(root/'wifi_egress.h',[('int obhodus_wifi_socket(int fd);','int obhodus_wifi_socket(int fd);\nbool obhodus_wifi_live(void);')])
    edit(root/'wifi_egress.c',[('int obhodus_wifi_socket(int fd) {','bool obhodus_wifi_live(void) { return live(atomic_load(&current)); }\nint obhodus_wifi_socket(int fd) {')])
    edit(root/'dpi_session.c',[
        ('char *args[]={"ciadpi","-i","socks5://127.0.0.1","-c","128","-U","-K","t","-s1",NULL};',
         'char *args[]={"ciadpi","-i","socks5://127.0.0.1","-c","128","-K","t","-s1","-A","n","-K","u",NULL};'),
        ('parse_args(9,args)','parse_args(12,args)'),
    ])
    print("PINNED AUTHENTICATED UDP OVERLAY PASS")
if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    apply(Path(sys.argv[1]))
