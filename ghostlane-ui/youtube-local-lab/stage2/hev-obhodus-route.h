#ifndef HEV_OBHODUS_ROUTE_H
#define HEV_OBHODUS_ROUTE_H
#include "hev-obhodus-route-api.h"
#include <lwip/ip_addr.h>
int hev_obhodus_select_server(int,const ip_addr_t *,uint16_t,const ip_addr_t *,uint16_t,HevConfigServer **);
#endif
