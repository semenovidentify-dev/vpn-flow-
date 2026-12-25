"""Loopback-only test of authenticated UDP. No network or physical Android claims."""
import ctypes,socket,struct,sys,threading,time
from pathlib import Path
lib=ctypes.CDLL(str(Path(sys.argv[1]).resolve()))
def rx(s,n):
    out=b''
    while len(out)<n:
        v=s.recv(n-len(out))
        if not v:break
        out+=v
    return out
def auth(c,password=b'b'*64):
    c.sendall(b'\x05\x01\x02')
    assert rx(c,2)==b'\x05\x02'
    c.sendall(b'\x01\x20'+b'a'*32+b'\x40'+password)
    return rx(c,2)
def control(p):
    c=socket.create_connection(('127.0.0.1',p),timeout=2)
    assert auth(c)==b'\x01\x00'
    return c
def bind_udp():
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    s.bind(('127.0.0.1',0));s.settimeout(.18)
    return s
def frame(dest,payload):
    return b'\x00\x00\x00\x01'+socket.inet_aton('127.0.0.1')+struct.pack('!H',dest)+payload
def deny(c,ip,port):
    c.sendall(b'\x05\x03\x00\x01'+socket.inet_aton(ip)+struct.pack('!H',port))
    r=rx(c,10); assert not r or r[1]!=0,r
def no_datagram(s):
    try:
        assert False, s.recvfrom(1024)
    except socket.timeout:pass
for _ in range(3):
    with bind_udp() as target, bind_udp() as legit, bind_udp() as intruder, bind_udp() as other:
        p=lib.lab_start();assert p>0
        try:
            with control(p) as c: deny(c,'0.0.0.0',0)
            with control(p) as c: deny(c,'127.0.0.1',0)
            with control(p) as c: deny(c,'127.0.0.2',legit.getsockname()[1])
            assert lib.lab_protected()==lib.lab_bound()==0
            with control(p) as c:
                c.sendall(b'\x05\x03\x00\x01'+socket.inet_aton('127.0.0.1')+struct.pack('!H',legit.getsockname()[1]))
                r=rx(c,10);assert r[:4]==b'\x05\x00\x00\x01',r
                relay=('127.0.0.1',struct.unpack('!H',r[8:10])[0])
                t=target.getsockname()[1]
                # Other local process knows relay, but its source port is not authorized.
                intruder.sendto(frame(t,b'bad'),relay);no_datagram(target)
                legit.sendto(frame(t,b'hello'),relay)
                payload,remote=target.recvfrom(1024);assert payload==b'hello'
                target.sendto(b'reply',remote)
                r,_=legit.recvfrom(1024);assert r==frame(t,b'reply'),r
                # A session cannot silently redirect the datagram to another target.
                legit.sendto(frame(other.getsockname()[1],b'wrong'),relay);no_datagram(other);no_datagram(target)
                legit.sendto(frame(t,b'x'*20000),relay);no_datagram(target)
                legit.sendto(b'\x00\x00\x01\x01'+b'\x00'*6,relay);no_datagram(target)
                legit.sendto(frame(t,b'live'),relay);assert target.recvfrom(1024)[0]==b'live'
                assert lib.lab_protected()==lib.lab_bound()==1
                lib.lab_revoke()
                legit.sendto(frame(t,b'no'),relay);no_datagram(target)
        finally:lib.lab_stop()
print("PINNED UDP: authenticated source port, injection denied, target fence, malformed/truncated frames, revocation and restart PASS")
