#pragma once
#include <stdint.h>
typedef struct {uint32_t addr;} ip4_addr_t;
typedef struct {uint32_t addr[4];} ip6_addr_t;
typedef struct {int type;ip4_addr_t v4;ip6_addr_t v6;} ip_addr_t;
#define IP_IS_V4(x) ((x)->type==4)
#define IP_IS_V6(x) ((x)->type==6)
#define ip_2_ip4(x) (&(x)->v4)
#define ip_2_ip6(x) (&(x)->v6)
