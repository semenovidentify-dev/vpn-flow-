#include "wifi_egress.h"
#include <errno.h>
#include <stddef.h>
#ifdef __ANDROID__
#include <android/multinetwork.h>
#endif
static _Atomic(struct wifi_egress *) current;
bool wifi_egress_init(struct wifi_egress *g,uint64_t handle,void *owner,bool (*protect)(void *,int),int (*bind)(uint64_t,int),
 int (*resolve)(uint64_t,const char *,const char *,const struct addrinfo *,struct addrinfo **),void (*release)(struct addrinfo *)) {
    if (!g || !handle || !protect || !bind || !resolve || !release) return false;
    g->handle=handle;g->owner=owner;g->protect=protect;g->bind=bind;g->resolve=resolve;g->release=release;
    atomic_init(&g->active,true);
    return true;
}
void wifi_egress_revoke(struct wifi_egress *g) { if(g) atomic_store_explicit(&g->active,false,memory_order_release); }
static bool live(struct wifi_egress *g) { return g && atomic_load_explicit(&g->active,memory_order_acquire); }
static int blocked(void) { errno=ENETDOWN; return -1; }
int wifi_egress_socket(struct wifi_egress *g,int fd) {
    if(fd<0 || !live(g)) return blocked();
    /* Never call connect/send until both Android protections were confirmed. */
    if(!g->protect(g->owner,fd) || !live(g)) return blocked();
    if(g->bind(g->handle,fd)!=0 || !live(g)) return blocked();
    /* Android keeps this fd on the immutable handle even after Wi-Fi loss;
       it never switches it to the cellular default network. */
    return 0;
}
int wifi_egress_resolve(struct wifi_egress *g,const char *host,const char *service,const struct addrinfo *hints,struct addrinfo **out) {
    if(!out) return EAI_FAIL;
    *out=NULL;
    if(!live(g) || !host) return EAI_FAIL;
    struct addrinfo *resolved=NULL;
    int status=g->resolve(g->handle,host,service,hints,&resolved);
    if(status || !resolved || !live(g)) {
        if(resolved) g->release(resolved);
        return status ? status : EAI_FAIL;
    }
    *out=resolved;
    return 0;
}
bool obhodus_wifi_attach(struct wifi_egress *g) {
    struct wifi_egress *none=NULL;
    return live(g) && atomic_compare_exchange_strong(&current,&none,g);
}
void obhodus_wifi_detach(struct wifi_egress *g) {
    if(!g) return;
    wifi_egress_revoke(g);
    struct wifi_egress *expected=g;
    atomic_compare_exchange_strong(&current,&expected,NULL);
}
int obhodus_wifi_socket(int fd) { return wifi_egress_socket(atomic_load(&current),fd); }
int obhodus_wifi_resolve(const char *host,const char *service,const struct addrinfo *hints,struct addrinfo **out) {
    return wifi_egress_resolve(atomic_load(&current),host,service,hints,out);
}
#ifdef __ANDROID__
static int android_bind(uint64_t handle,int fd) { return android_setsocknetwork((net_handle_t)handle,fd); }
static int android_resolve(uint64_t handle,const char *name,const char *service,const struct addrinfo *hints,struct addrinfo **out) {
    return android_getaddrinfofornetwork((net_handle_t)handle,name,service,hints,out);
}
bool wifi_egress_android_init(struct wifi_egress *g,uint64_t handle,void *owner,bool (*protect)(void *,int)) {
    return wifi_egress_init(g,handle,owner,protect,android_bind,android_resolve,freeaddrinfo);
}
#endif
