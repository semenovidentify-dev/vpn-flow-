#ifndef OBHODUS_WIFI_EGRESS_H
#define OBHODUS_WIFI_EGRESS_H
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>
#include <netdb.h>
/* One immutable, explicitly validated physical Wi-Fi Network handle per run.
 * Owner revokes before stopping and joins the run before disposing the guard. */
struct wifi_egress {
    uint64_t handle;
    atomic_bool active;
    void *owner;
    bool (*protect)(void *owner, int fd);
    int (*bind)(uint64_t handle, int fd);
    int (*resolve)(uint64_t handle, const char *, const char *, const struct addrinfo *, struct addrinfo **);
    void (*release)(struct addrinfo *);
};
bool wifi_egress_init(struct wifi_egress *, uint64_t, void *, bool (*)(void *,int), int (*)(uint64_t,int),
    int (*)(uint64_t,const char *,const char *,const struct addrinfo *,struct addrinfo **), void (*)(struct addrinfo *));
void wifi_egress_revoke(struct wifi_egress *);
int wifi_egress_socket(struct wifi_egress *, int fd);
int wifi_egress_resolve(struct wifi_egress *,const char *,const char *,const struct addrinfo *,struct addrinfo **);
/* Calls below are the only production hook entry points pointed to ByeDPI.
 * Attach and detach are run-thread lifecycle operations; revoke is cross-thread. */
bool obhodus_wifi_attach(struct wifi_egress *);
void obhodus_wifi_detach(struct wifi_egress *);
int obhodus_wifi_socket(int fd);
int obhodus_wifi_resolve(const char *,const char *,const struct addrinfo *,struct addrinfo **);
#ifdef __ANDROID__
bool wifi_egress_android_init(struct wifi_egress *,uint64_t,void *,bool (*)(void *,int));
#endif
#endif
