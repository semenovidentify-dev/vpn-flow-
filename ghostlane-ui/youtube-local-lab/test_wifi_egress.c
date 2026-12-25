#include "wifi_egress.h"
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
static struct wifi_egress a,b;
static int protect_calls,bind_calls,dns_calls,releases,scenario;
static uint64_t observed;
static struct addrinfo answer;
static bool protect(void *owner,int fd) {
    assert(owner==&a || owner==&b);assert(fd==7);
    protect_calls++;
    if(scenario==1) return false;
    if(scenario==2) wifi_egress_revoke(owner);
    return true;
}
static int bind_test(uint64_t handle,int fd) {
    assert(fd==7);observed=handle;bind_calls++;
    if(scenario==3) return -1;
    if(scenario==4) wifi_egress_revoke(&a);
    return 0;
}
static int resolve(uint64_t handle,const char *host,const char *service,const struct addrinfo *hints,struct addrinfo **out) {
    (void)service;(void)hints;
    assert(!strcmp(host,"example.test")); observed=handle;dns_calls++;
    *out=&answer;
    if(scenario==5) wifi_egress_revoke(&a);
    if(scenario==6) return EAI_AGAIN;
    return 0;
}
static void release(struct addrinfo *out) { assert(out==&answer); releases++; }
static void reset(int mode) {
    scenario=mode;protect_calls=bind_calls=dns_calls=releases=0;observed=0;
    assert(wifi_egress_init(&a,12345,&a,protect,bind_test,resolve,release));
}
int main(void) {
    struct addrinfo *out=&answer;
    assert(obhodus_wifi_socket(7)==-1 && errno==ENETDOWN);
    assert(obhodus_wifi_resolve("example.test",0,0,&out)!=0 && !out);
    assert(!wifi_egress_init(&a,0,&a,protect,bind_test,resolve,release));
    reset(0);assert(wifi_egress_init(&b,67890,&b,protect,bind_test,resolve,release));
    assert(obhodus_wifi_attach(&a));assert(!obhodus_wifi_attach(&b));
    assert(obhodus_wifi_socket(7)==0 && protect_calls==1 && bind_calls==1 && observed==12345);
    assert(obhodus_wifi_resolve("example.test",0,0,&out)==0 && out==&answer && observed==12345);
    wifi_egress_revoke(&a);assert(obhodus_wifi_socket(7)<0 && protect_calls==1);
    assert(obhodus_wifi_resolve("example.test",0,0,&out)!=0 && !out && dns_calls==1);
    obhodus_wifi_detach(&b);assert(obhodus_wifi_socket(7)<0);obhodus_wifi_detach(&a);
    for(int mode=1;mode<=4;mode++){
        reset(mode);assert(wifi_egress_socket(&a,7)<0);
        assert(protect_calls==1);assert(bind_calls==(mode>=3));
    }
    for(int mode=5;mode<=6;mode++){
        reset(mode);out=NULL;assert(wifi_egress_resolve(&a,"example.test",0,0,&out)!=0);
        assert(!out && releases==1 && dns_calls==1);
    }
    reset(0);assert(obhodus_wifi_attach(&a));obhodus_wifi_detach(&a);
    assert(obhodus_wifi_socket(7)<0);
    puts("WIFI EGRESS GUARD PASS");
    return 0;
}
