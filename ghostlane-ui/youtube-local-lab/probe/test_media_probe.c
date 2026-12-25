#include "media_probe.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static int calls;
static uint64_t total;
static void cb(void *owner,uint64_t n){assert(owner==(void *)5);calls++;total=n;}
int main(void){
    const char *ok[]={"googlevideo.com","rr1---sn-abc.googlevideo.com","RR1.GoogleVideo.COM"};
    const char *bad[]={"evilgooglevideo.com","googlevideo.com.evil","googlevideo.com/",".evil/googlevideo.com","googlevideo.com\n","youtube.com","google.com"};
    for(unsigned i=0;i<sizeof(ok)/sizeof(ok[0]);i++)assert(obd_media_hostname(ok[i],strlen(ok[i])));
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++)assert(!obd_media_hostname(bad[i],strlen(bad[i])));
    obd_media_note(1000000);assert(calls==0);
    obd_media_probe_arm(cb,(void *)5);assert(obd_media_probe_active());
    obd_media_note(200000);assert(calls==0);obd_media_note(80000);assert(calls==1&&total==280000);
    obd_media_note(1000000);assert(calls==1&&!obd_media_probe_active());
    obd_media_probe_arm(cb,(void *)5);obd_media_probe_cancel();obd_media_note(1000000);assert(calls==1);
    puts("PASS: fixed media hostname, manual one-shot transport signal and cancellation");
}
