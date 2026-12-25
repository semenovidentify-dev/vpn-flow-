#include "media_probe.h"
#include <stdatomic.h>
#include <string.h>
#define OBD_MEDIA_THRESHOLD (256u * 1024u)
static _Atomic bool active;
static uint64_t received;
static void (*callback)(void *,uint64_t);
static void *context;
void obd_media_probe_arm(void (*ready)(void *,uint64_t),void *owner){
    // Called only while owning the stopped single native session.
    atomic_store(&active,false);received=0;callback=ready;context=owner;
    atomic_store_explicit(&active,ready!=NULL,memory_order_release);
}
void obd_media_probe_cancel(void){atomic_store_explicit(&active,false,memory_order_release);}
bool obd_media_probe_active(void){return atomic_load_explicit(&active,memory_order_acquire);}
static char low(char c){return c>='A'&&c<='Z'?(char)(c-'A'+'a'):c;}
bool obd_media_hostname(const char *host,size_t len){
    const char suffix[]="googlevideo.com";const size_t n=sizeof(suffix)-1;
    if(!host||len<n||len>253)return false;
    if(len>n && host[len-n-1]!='.')return false;
    for(size_t i=0;i<len;i++){
        char c=low(host[i]);
        if(!((c>='a'&&c<='z')||(c>='0'&&c<='9')||c=='-'||c=='.'))return false;
    }
    for(size_t i=0;i<n;i++)if(low(host[len-n+i])!=suffix[i])return false;
    return true;
}
void obd_media_note(size_t bytes){
    if(!obd_media_probe_active()||!bytes)return;
    // Called only from the same existing event loop, no atomic counter or new
    // allocations. Bound the total to threshold + one maximum packet.
    if(UINT64_MAX-received<bytes)return;
    received+=bytes;
    if(received>=OBD_MEDIA_THRESHOLD && atomic_exchange(&active,false) && callback)
        callback(context,received);
}
