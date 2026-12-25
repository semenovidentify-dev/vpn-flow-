from pathlib import Path
import sys
p=Path(sys.argv[1])/'test_dpi_session.c'
s=p.read_text()
a='#include "dpi_session.h"'
b='if(strcmp(host,"example.test"))return EAI_NONAME;'
assert s.count(a)==s.count(b)==1
s=s.replace(a,a+'\n#include "media_probe.h"')
s=s.replace(b,'if(strcmp(host,"example.test") && strcmp(host,"media.googlevideo.com"))return EAI_NONAME;')
s+='''
static atomic_int media_callbacks;
static void media_cb(void *owner,uint64_t n){(void)owner;assert(n>=262144);atomic_fetch_add(&media_callbacks,1);}
void lab_arm_media(void){atomic_store(&media_callbacks,0);obd_media_probe_arm(media_cb,NULL);}
void lab_cancel_media(void){obd_media_probe_cancel();}
int lab_media_count(void){return atomic_load(&media_callbacks);}
'''
p.write_text(s)
