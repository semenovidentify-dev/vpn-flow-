#include "dpi_program.h"
#include <stdio.h>
#include <string.h>
int obd_build_dpi_argv(const struct obd_dpi_program *p,struct obd_dpi_argv *out) {
    if(!out)return -1;
    memset(out,0,sizeof(*out));
    if(!p||p->count<1||p->count>OBD_MAX_STEPS||p->udp_fake>1)return -1;
    /* The only external degrees of freedom are the bounded per-step enum/offset
     * and 0/1 fake UDP count. No network, auth, cache, proxy, routing, TTL,
     * DNS, SNI value, file path, random repeat, or adaptive group parameters. */
    char *prefix[]={"ciadpi","-i","socks5://127.0.0.1","-c","128","-K","t"};
    for(size_t i=0;i<sizeof(prefix)/sizeof(prefix[0]);i++)out->args[out->count++]=prefix[i];
    for(size_t i=0;i<p->count;i++){
        struct obd_dpi_step s=p->steps[i];
        if(s.op>OBD_DISORDER||s.anchor>OBD_SNI_END||s.bytes<1||s.bytes>64)goto fail;
        const char ops[]={'s','r','d'};
        const char *anchors[]={"","+s","+sm","+se"};
        int n=snprintf(out->tokens[i],sizeof(out->tokens[i]),"-%c%u%s",ops[s.op],(unsigned)s.bytes,anchors[s.anchor]);
        if(n<0||(size_t)n>=sizeof(out->tokens[i]))goto fail;
        out->args[out->count++]=out->tokens[i];
    }
    out->args[out->count++]="-A";out->args[out->count++]="n"; // a static second group, no auto retry
    out->args[out->count++]="-K";out->args[out->count++]="u";
    if(p->udp_fake)out->args[out->count++]="-a1";
    if(out->count>=OBD_MAX_ARGS)goto fail;
    return out->count;
fail:
    memset(out,0,sizeof(*out));
    return -1;
}
