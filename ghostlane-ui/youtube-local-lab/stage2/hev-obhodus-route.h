#ifndef HEV_OBHODUS_ROUTE_H
#define HEV_OBHODUS_ROUTE_H
#include "hev-config.h"
#include <lwip/ip_addr.h>
#include <stdint.h>
enum { OBD_BASELINE=0, OBD_LOCAL=1, OBD_FORCE_RTC=2, OBD_HOLD=3 };
typedef int (*HevObhodusSelect)(void *,int,const uint8_t *,int,uint16_t,const uint8_t *,int,uint16_t);
typedef struct _HevObhodusRoutes {
    HevObhodusSelect select;
    void *owner;
    unsigned short local_port;
    const char *local_user,*local_pass,*force_user,*force_pass;
    HevConfigServer local,force;
    int initialized;
} HevObhodusRoutes;
/* Only called inside the existing HEV native-run lock. No extra thread/daemon. */
void hev_obhodus_routes_set(HevObhodusRoutes *);
int hev_obhodus_select_server(int,const ip_addr_t *,uint16_t,const ip_addr_t *,uint16_t,HevConfigServer **);
#endif
