#include "hev-obhodus-route.h"
#include <string.h>
#include <pthread.h>
#include <stdatomic.h>
static _Atomic(HevObhodusRoutes *) active_routes;
static pthread_t route_thread;
void hev_obhodus_routes_set(HevObhodusRoutes *r) {
    if(r){r->initialized=0;route_thread=pthread_self();}
    atomic_store_explicit(&active_routes,r,memory_order_release);
}
static int ip_bytes(const ip_addr_t *ip,uint8_t out[16]) {
    if(IP_IS_V4(ip)){memcpy(out,&ip_2_ip4(ip)->addr,4);return 4;}
    if(IP_IS_V6(ip)){memcpy(out,ip_2_ip6(ip)->addr,16);return 16;}
    return 0;
}
static int present(const char *s){return s&&*s;}
int hev_obhodus_select_server(int proto,const ip_addr_t *src,uint16_t sport,const ip_addr_t *dst,uint16_t dport,HevConfigServer **server) {
    *server=NULL;
    HevObhodusRoutes *r=atomic_load_explicit(&active_routes,memory_order_acquire);
    if(!r)return OBD_BASELINE; // disabled: no allocations, JNI, resolver or extra thread
    if(!pthread_equal(route_thread,pthread_self()) || !r->select)return OBD_HOLD;
    uint8_t sb[16],db[16];int sn=ip_bytes(src,sb),dn=ip_bytes(dst,db);
    if(!sn||!dn||sn!=dn||!sport||!dport)return OBD_HOLD;
    int choice=r->select(r->owner,proto,sb,sn,sport,db,dn,dport);
    if(choice==OBD_BASELINE)return OBD_BASELINE;
    if(!r->initialized){
        HevConfigServer *base=hev_config_get_socks5_server();
        if(!base)return OBD_HOLD;
        r->local=*base;r->force=*base;
        memset(r->local.addr,0,sizeof(r->local.addr));memcpy(r->local.addr,"127.0.0.1",10);
        r->local.port=r->local_port;r->local.user=r->local_user;r->local.pass=r->local_pass;
        r->local.mark=0;r->local.pipeline=0;
        r->force.user=r->force_user;r->force.pass=r->force_pass;
        r->initialized=1;
    }
    if(choice==OBD_LOCAL && proto==6 && r->local.port && present(r->local.user)&&present(r->local.pass)){
        *server=&r->local;return OBD_LOCAL;
    }
    if(choice==OBD_FORCE_RTC && present(r->force.user)&&present(r->force.pass)){
        *server=&r->force;return OBD_FORCE_RTC;
    }
    /* No direct UDP fallback, no guess when UID is unknown or endpoint absent. */
    return OBD_HOLD;
}
