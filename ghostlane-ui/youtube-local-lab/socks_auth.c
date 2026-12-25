#include "socks_auth.h"
#include <string.h>
static bool hex(const char *s,size_t n) {
    if(!s || strlen(s)!=n)return false;
    for(size_t i=0;i<n;i++)if(!((s[i]>='a'&&s[i]<='f')||(s[i]>='0'&&s[i]<='9')))return false;
    return true;
}
bool obd_auth_init(struct obd_auth *a,const char *u,const char *p) {
    if(!a)return false;
    obd_auth_clear(a);
    if(!hex(u,OBD_USER_BYTES)||!hex(p,OBD_PASS_BYTES))return false;
    memcpy(a->user,u,OBD_USER_BYTES);memcpy(a->pass,p,OBD_PASS_BYTES);a->configured=true;
    return true;
}
bool obd_auth_verify(const struct obd_auth *a,const uint8_t *u,size_t un,const uint8_t *p,size_t pn) {
    if(!a||!a->configured||!u||!p||un!=OBD_USER_BYTES||pn!=OBD_PASS_BYTES)return false;
    unsigned diff=0;
    for(size_t i=0;i<OBD_USER_BYTES;i++)diff|=(uint8_t)a->user[i]^u[i];
    for(size_t i=0;i<OBD_PASS_BYTES;i++)diff|=(uint8_t)a->pass[i]^p[i];
    return diff==0;
}
void obd_auth_clear(struct obd_auth *a) {
    if(a){ volatile unsigned char *v=(volatile unsigned char *)a;
        for(size_t i=0;i<sizeof(*a);i++)v[i]=0; }
}
