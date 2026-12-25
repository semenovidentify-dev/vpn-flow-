#!/usr/bin/env python3
"""Wire the bounded typed program ABI to JNI, no external strings or shell."""
from pathlib import Path
import sys
def edit(p,old,new):
    s=p.read_text();assert s.count(old)==1,(str(p),old[:80])
    p.write_text(s.replace(old,new,1))
def apply(native, kotlin):
    p=native/'dpi_jni.c'
    edit(p,'jlong generation,jstring username,jstring password){','jlong generation,jstring username,jstring password,jintArray triplets,jint fake){')
    edit(p,'    if(!service||!username||!password||handle==0)return -1;','''    if(!service||!username||!password||handle==0||!triplets||fake<0||fake>1)return -1;
    jsize n=(*e)->GetArrayLength(e,triplets);
    if(n<3||n>OBD_MAX_STEPS*3||n%3)return -1;
    jint values[OBD_MAX_STEPS*3]={0};
    (*e)->GetIntArrayRegion(e,triplets,0,n,values);
    if((*e)->ExceptionCheck(e)){(*e)->ExceptionClear(e);return -1;}
    struct obd_dpi_program program={0};
    program.count=(size_t)n/3;program.udp_fake=(uint8_t)fake;
    for(jsize i=0;i<n;i+=3){
        if(values[i]<0||values[i]>OBD_DISORDER||values[i+1]<1||values[i+1]>64||
           values[i+2]<0||values[i+2]>OBD_SNI_END)return -1;
        program.steps[i/3]=(struct obd_dpi_step){(uint8_t)values[i],(uint8_t)values[i+1],(uint8_t)values[i+2]};
    }''')
    edit(p,'result=dpi_session_start_with_callback(&session,&wifi,u,p,ended,NULL);',
        'result=dpi_session_start_program(&session,&wifi,u,p,&program,ended,NULL);')
    edit(kotlin,'suspend fun start(network: Network): Endpoint? = mutex.withLock {',
         'suspend fun start(network: Network,program:TypedDpiProgram=TypedDpiProgram.builtIn()): Endpoint? = mutex.withLock {')
    edit(kotlin,'val port=nativeStart(service,network.networkHandle,token,user,password)',
         'val port=nativeStart(service,network.networkHandle,token,user,password,program.nativeTriples(),program.udpFake)')
    edit(kotlin,'network: Long,generation: Long,user: String,password: String): Int',
         'network: Long,generation: Long,user: String,password: String,triplets:IntArray,udpFake:Int): Int')
    print("BOUNDED CHECKED JNI ABI OVERLAY PASS")
if __name__=="__main__":
    assert len(sys.argv)==3 and not sys.flags.optimize
    apply(Path(sys.argv[1]),Path(sys.argv[2]))
