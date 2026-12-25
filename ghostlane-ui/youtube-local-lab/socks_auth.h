#ifndef OBHODUS_SOCKS_AUTH_H
#define OBHODUS_SOCKS_AUTH_H
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#define OBD_USER_BYTES 32
#define OBD_PASS_BYTES 64
struct obd_auth {
    char user[OBD_USER_BYTES], pass[OBD_PASS_BYTES];
    bool configured;
};
/* Fixed random hex credentials for each native run, never stored on disk/logged. */
bool obd_auth_init(struct obd_auth *,const char *,const char *);
bool obd_auth_verify(const struct obd_auth *,const uint8_t *,size_t,const uint8_t *,size_t);
void obd_auth_clear(struct obd_auth *);
#endif
