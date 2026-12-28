#include <assert.h>
#include <string.h>
#include <stdio.h>
#include "hev-obhodus-route.h"
static HevConfigServer base = { .user="front", .pass="front-pass",.port=9800,.udp_in_udp=0,.pipeline=1,.mark=23 };
HevConfigServer *hev_config_get_socks5_server(void){return &base;}
static int decision=0;
static int choose(void *owner,int proto,const uint8_t *src,int sn,uint16_t sport,const uint8_t *dst,int dn,uint16_t dport){
 (void)owner;(void)proto;(void)src;(void)dst;assert(sn==4&&dn==4&&sport&&dport);return decision;
}
int main(void){
 strcpy(base.addr,"127.0.0.1");
 ip_addr_t src={.type=4,.v4={.addr=0x0100007f}},dst={.type=4,.v4={.addr=0x08080808}};
 HevConfigServer *server;
 HevObhodusRoutes routes={.select=choose,.owner=0,.local_port=9900,.local_user="local",.local_pass="local-pass",
  .force_user="force",.force_pass="force-pass",.force_port=0};
 assert(hev_obhodus_select_server(6,&src,1234,&dst,443,&server)==OBD_BASELINE&&server==NULL);
 hev_obhodus_routes_set(&routes);
 decision=OBD_BASELINE;
 assert(hev_obhodus_select_server(6,&src,1234,&dst,443,&server)==OBD_BASELINE&&server==NULL);
 decision=OBD_FORCE_RTC;
 assert(hev_obhodus_select_server(17,&src,1234,&dst,53,&server)==OBD_FORCE_RTC);
 assert(server->port==9800&&server->udp_in_udp==0&&server->mark==23&&server->pipeline==1);
 decision=OBD_LOCAL;
 assert(hev_obhodus_select_server(6,&src,1234,&dst,443,&server)==OBD_LOCAL&&server->port==9900);
 assert(hev_obhodus_select_server(17,&src,1234,&dst,53,&server)==OBD_HOLD);
 // Same shared route with explicit independently authenticated AWG endpoint.
 routes.force_port=10001;hev_obhodus_routes_set(&routes);
 decision=OBD_FORCE_RTC;
 assert(hev_obhodus_select_server(6,&src,1234,&dst,443,&server)==OBD_FORCE_ALT);
 assert(server->port==10001&&server->udp_in_udp==1&&server->mark==0&&server->pipeline==0);
 assert(strcmp(server->addr,"127.0.0.1")==0&&strcmp(server->user,"force")==0);
 assert(hev_obhodus_select_server(17,&src,1234,&dst,53,&server)==OBD_FORCE_ALT);
 assert(server->udp_in_udp==1&&server->udp_addr[0]==0);
 decision=OBD_HOLD;
 assert(hev_obhodus_select_server(6,&src,1234,&dst,443,&server)==OBD_HOLD&&server==NULL);
 routes.force_pass=NULL;hev_obhodus_routes_set(&routes);decision=OBD_FORCE_RTC;
 assert(hev_obhodus_select_server(6,&src,1234,&dst,443,&server)==OBD_HOLD&&server==NULL);
 hev_obhodus_routes_set(NULL);
 assert(hev_obhodus_select_server(6,&src,1234,&dst,443,&server)==OBD_BASELINE&&server==NULL);
 puts("AWG_FORCE_ROUTE_NATIVE_MATRIX_PASS");
}
