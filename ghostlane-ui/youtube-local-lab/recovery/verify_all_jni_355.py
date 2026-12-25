#!/usr/bin/env python3
"""Read DEX method definitions (not just strings) from actual signed APK."""
import struct,sys,zipfile
TARGET='Lorg/olcbox/app/vpn/YoutubeDpiSession353;'
REQUIRED={('onNativeDpiEnded','(J)V'),('onNativeDpiMedia','(JJ)V'),('nativeStart','(Landroid/net/VpnService;JJLjava/lang/String;Ljava/lang/String;[IIZ)I'),('nativeRevoke','()V'),('nativeStop','()V')}
def uleb(d,p):
    n=0
    for i in range(5):
        x=d[p];p+=1;n|=(x&127)<<(7*i)
        if x<128:return n,p
    raise ValueError('bad ULEB')
def methods(d):
    assert d[:4]==b'dex\n'
    u16=lambda p:struct.unpack_from('<H',d,p)[0]
    u32=lambda p:struct.unpack_from('<I',d,p)[0]
    strings_n,strings_o,types_n,types_o,protos_n,protos_o,fields_n,fields_o,methods_n,methods_o,classes_n,classes_o=struct.unpack_from('<12I',d,56)
    def string(i):
        assert 0<=i<strings_n
        _,p=uleb(d,u32(strings_o+4*i));return d[p:d.index(b'\0',p)].decode('utf-8','replace')
    def typ(i):return string(u32(types_o+4*i))
    def proto(i):
        p=protos_o+12*i;out=typ(u32(p+4));args=u32(p+8)
        return '('+(''.join(typ(u16(args+4+2*j)) for j in range(u32(args))) if args else '')+')'+out
    for i in range(classes_n):
        p=classes_o+32*i
        if typ(u32(p))!=TARGET:continue
        q=u32(p+24)
        if not q:return set()
        static,q=uleb(d,q);instance,q=uleb(d,q);direct,q=uleb(d,q);virtual,q=uleb(d,q)
        for _ in range(static+instance): _,q=uleb(d,q);_,q=uleb(d,q)
        found=set()
        for count in (direct,virtual):
            idx=0
            for _ in range(count):
                delta,q=uleb(d,q);idx+=delta;flags,q=uleb(d,q);code,q=uleb(d,q)
                p=methods_o+8*idx;cls,pr,name=struct.unpack_from('<HHI',d,p)
                assert typ(cls)==TARGET
                name=string(name);sig=proto(pr)
                if (name,sig) in REQUIRED:
                    assert (flags&0x100)!=0 if name.startswith('native') else code!=0,(name,flags,code)
                    found.add((name,sig))
        return found
    return None

BOUNDARIES={
    TARGET:REQUIRED,
    'Lorg/olcbox/app/vpn/YoutubeHevRoute353;':{('nativeRun','(Ljava/lang/String;IILjava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Lorg/olcbox/app/vpn/YoutubeHevRoute353$Classifier;)I')},
    'Lorg/olcbox/app/vpn/YoutubeHevRoute353$Classifier;':{('selectOriginalFlow','(I[BI[BI)I')},
}
with zipfile.ZipFile(sys.argv[1]) as z:
    dex=[z.read(n) for n in z.namelist() if n.startswith('classes') and n.endswith('.dex')]
    for TARGET,REQUIRED in BOUNDARIES.items():
        found=[f for d in dex if (f:=methods(d)) is not None]
        assert len(found)==1,(TARGET,found)
        missing=REQUIRED-found[0]
        assert not missing,(TARGET,sorted(missing))
        print('OBHODUS_355_RELEASE_DEX_JNI_BOUNDARY PASS'.replace('\u200b',''),TARGET,sorted(REQUIRED))
print('OBHODUS_355_ALL_SEVEN_JNI_METHODS PASS')
