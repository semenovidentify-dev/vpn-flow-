#ifndef OBD_MEDIA_PROBE_H
#define OBD_MEDIA_PROBE_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
/* Explicit manual probe only; callbacks fire once on the existing event-loop
 * thread. No per-packet logging, host storage, timers or additional threads. */
void obd_media_probe_arm(void (*ready)(void *,uint64_t),void *owner);
void obd_media_probe_cancel(void);
bool obd_media_probe_active(void);
bool obd_media_hostname(const char *host,size_t len);
void obd_media_note(size_t bytes);
#endif
