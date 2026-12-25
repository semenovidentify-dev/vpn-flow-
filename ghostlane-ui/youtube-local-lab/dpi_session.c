#include "dpi_session.h"
#include "params.h"
#include "proxy.h"
#include <errno.h>
#include <getopt.h>
#include <string.h>
#include <sys/eventfd.h>
#include <unistd.h>
/* Upstream MIT ByeDPI, invoked without main()/run()/process signal handlers. */
extern int parse_args(int,char **);
extern void clear_params(char *,char **);
extern int get_default_ttl(void);
static pthread_mutex_t gate=PTHREAD_MUTEX_INITIALIZER;
static struct dpi_session *owner;
static struct params defaults;
static bool defaults_set;
static void *session_run(void *ptr) {
    struct dpi_session *s=ptr;
    obhodus_start_event_loop(s->listener_fd,s->read_fd);
    wifi_egress_revoke(s->guard);
    atomic_store(&s->running,false);
    if(s->ended)s->ended(s->ended_owner);
    return NULL;
}
static void reset_engine(void) {
    obhodus_clear_auth();
    clear_params(NULL,NULL);
    params=defaults;
}
int dpi_session_start_with_callback(struct dpi_session *s,struct wifi_egress *g,const char *u,const char *p,void (*ended)(void *),void *ended_owner) {
    if(!s||!g)return -1;
    pthread_mutex_lock(&gate);
    if(owner){pthread_mutex_unlock(&gate);return -1;}
    if(!defaults_set){defaults=params;defaults_set=true;}
    params=defaults;
    memset(s,0,sizeof(*s));atomic_init(&s->running,false);
    s->cancel_fd=s->read_fd=s->listener_fd=-1;s->guard=g;s->ended=ended;s->ended_owner=ended_owner;
    /* Fixed, lightweight TLS-only first probe, no strategy scanning, fake packet
       bursts, auto-reconnect profiles, logging per packet or writable cache. */
    char *args[]={"ciadpi","-i","socks5://127.0.0.1","-c","128","-U","-K","t","-s1",NULL};
    optind=0;
    if(parse_args(9,args)!=0 || params.mode!=MODE_SOCKS5)goto fail;
    params.debug=0;
    if(!params.def_ttl && (params.def_ttl=get_default_ttl())<1)goto fail;
    if(obhodus_set_auth(u,p)<0)goto fail;
    if(!obhodus_wifi_attach(g))goto fail;
    params.laddr.in.sin_port=0;
    s->listener_fd=listen_socket(&params.laddr);
    if(s->listener_fd<0)goto fail;
    struct sockaddr_in bound={0};socklen_t n=sizeof(bound);
    if(getsockname(s->listener_fd,(struct sockaddr *)&bound,&n))goto fail;
    s->port=ntohs(bound.sin_port);
    s->cancel_fd=eventfd(0,EFD_NONBLOCK|EFD_CLOEXEC);
    if(s->cancel_fd<0 || (s->read_fd=dup(s->cancel_fd))<0)goto fail;
    atomic_store(&s->running,true);
    if(pthread_create(&s->thread,NULL,session_run,s)!=0){atomic_store(&s->running,false);goto fail;}
    owner=s;
    pthread_mutex_unlock(&gate);return s->port;
fail:
    if(s->listener_fd>=0)close(s->listener_fd);
    if(s->cancel_fd>=0)close(s->cancel_fd);
    if(s->read_fd>=0)close(s->read_fd);
    obhodus_wifi_detach(g);reset_engine();
    pthread_mutex_unlock(&gate);return -1;
}
int dpi_session_start(struct dpi_session *s,struct wifi_egress *g,const char *u,const char *p){return dpi_session_start_with_callback(s,g,u,p,NULL,NULL);}
void dpi_session_stop(struct dpi_session *s) {
    if(!s)return;
    pthread_mutex_lock(&gate);
    if(owner!=s){pthread_mutex_unlock(&gate);return;}
    wifi_egress_revoke(s->guard); // first, blocks every new physical route
    uint64_t one=1;
    while(write(s->cancel_fd,&one,sizeof(one))<0 && errno==EINTR){}
    pthread_join(s->thread,NULL);
    close(s->cancel_fd);
    obhodus_wifi_detach(s->guard);reset_engine();
    owner=NULL;s->port=0;
    pthread_mutex_unlock(&gate);
}
