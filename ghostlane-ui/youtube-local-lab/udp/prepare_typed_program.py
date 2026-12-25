#!/usr/bin/env python3
"""Second independent native experiment. Depends on authenticated UDP overlay."""
import sys,shutil
from pathlib import Path
from prepare_pinned_udp import edit
HERE=Path(__file__).resolve().parent
def apply(root):
    for name in ('dpi_program.c','dpi_program.h'):shutil.copyfile(HERE/name,root/name)
    edit(root/'dpi_session.h',[
      ('#include "wifi_egress.h"','#include "wifi_egress.h"\n#include "dpi_program.h"'),
      ('void dpi_session_stop(struct dpi_session *);','int dpi_session_start_program(struct dpi_session *,struct wifi_egress *,const char *,const char *,const struct obd_dpi_program *,void (*)(void *),void *);\nvoid dpi_session_stop(struct dpi_session *);'),
    ])
    edit(root/'dpi_session.c',[
      ('int dpi_session_start_with_callback(struct dpi_session *s,struct wifi_egress *g,const char *u,const char *p,void (*ended)(void *),void *ended_owner) {',
       'int dpi_session_start_program(struct dpi_session *s,struct wifi_egress *g,const char *u,const char *p,const struct obd_dpi_program *program,void (*ended)(void *),void *ended_owner) {'),
      ('char *args[]={"ciadpi","-i","socks5://127.0.0.1","-c","128","-K","t","-s1","-A","n","-K","u",NULL};\n    optind=0;\n    if(parse_args(12,args)!=0 || params.mode!=MODE_SOCKS5)goto fail;',
       'struct obd_dpi_argv argv;\n    int argc=obd_build_dpi_argv(program,&argv);\n    if(argc<0)goto fail;\n    optind=0;\n    if(parse_args(argc,argv.args)!=0 || params.mode!=MODE_SOCKS5)goto fail;'),
      ('int dpi_session_start(struct dpi_session *s,struct wifi_egress *g,const char *u,const char *p){',
       '''int dpi_session_start_with_callback(struct dpi_session *s,struct wifi_egress *g,const char *u,const char *p,void (*ended)(void *),void *arg){
    const struct obd_dpi_program builtin={.steps={{OBD_SPLIT,1,OBD_ABSOLUTE}},.count=1,.udp_fake=0};
    return dpi_session_start_program(s,g,u,p,&builtin,ended,arg);
}
int dpi_session_start(struct dpi_session *s,struct wifi_egress *g,const char *u,const char *p){'''),
    ])
    edit(root/'test_dpi_session.c',[
      ('void lab_stop(void){dpi_session_stop(&s);}',
       '''int lab_start_program(const struct obd_dpi_program *program){
    if(!wifi_egress_init(&g,12345,NULL,fake_protect,fake_bind,fake_resolve,freeaddrinfo))return -1;
    atomic_store(&protected_sockets,0);atomic_store(&bound_sockets,0);atomic_store(&resolved_hosts,0);
    return dpi_session_start_program(&s,&g,"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",program,NULL,NULL);
}
void lab_stop(void){dpi_session_stop(&s);}'''),
    ])
    print("BOUNDED NATIVE PROGRAM ADAPTER PASS")
if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    apply(Path(sys.argv[1]))
