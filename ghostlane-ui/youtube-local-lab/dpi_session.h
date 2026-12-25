#ifndef OBHODUS_DPI_SESSION_H
#define OBHODUS_DPI_SESSION_H
#include "wifi_egress.h"
#include <pthread.h>
struct dpi_session {
    struct wifi_egress *guard;
    pthread_t thread;
    int cancel_fd, read_fd, listener_fd, port;
    atomic_bool running;
    void (*ended)(void *);
    void *ended_owner;
};
/* The caller supplies one validated Wi-Fi generation and per-run random credentials.
 * A successful start returns an already-bound ephemeral localhost port; no polling. */
int dpi_session_start(struct dpi_session *,struct wifi_egress *,const char *,const char *);
int dpi_session_start_with_callback(struct dpi_session *,struct wifi_egress *,const char *,const char *,void (*)(void *),void *);
void dpi_session_stop(struct dpi_session *);
#endif
