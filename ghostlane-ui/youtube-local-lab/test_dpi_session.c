#include "dpi_session.h"
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <assert.h>
static struct wifi_egress g;
static struct dpi_session s;
static atomic_int protected_sockets, bound_sockets, resolved_hosts;
static bool fake_protect(void *owner,int fd){(void)owner;(void)fd;atomic_fetch_add(&protected_sockets,1);return true;}
static int fake_bind(uint64_t handle,int fd){(void)fd;assert(handle==12345);atomic_fetch_add(&bound_sockets,1);return 0;}
static int fake_resolve(uint64_t handle,const char *host,const char *service,const struct addrinfo *hints,struct addrinfo **out){
    assert(handle==12345);
    if(strcmp(host,"example.test"))return EAI_NONAME;
    atomic_fetch_add(&resolved_hosts,1);
    return getaddrinfo("127.0.0.1",service,hints,out);
}
int lab_start(void){
    if(!wifi_egress_init(&g,12345,NULL,fake_protect,fake_bind,fake_resolve,freeaddrinfo))return -1;
    atomic_store(&protected_sockets,0);atomic_store(&bound_sockets,0);atomic_store(&resolved_hosts,0);
    return dpi_session_start(&s,&g,"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb");
}
void lab_stop(void){dpi_session_stop(&s);}
void lab_revoke(void){wifi_egress_revoke(&g);}
int lab_protected(void){return atomic_load(&protected_sockets);}
int lab_bound(void){return atomic_load(&bound_sockets);}
int lab_resolved(void){return atomic_load(&resolved_hosts);}
