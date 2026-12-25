"""Loopback-only end-to-end native proxy. No external traffic or untrusted APK."""
import ctypes,socket,struct,threading,time
from pathlib import Path
import sys
lib=ctypes.CDLL(str(Path(sys.argv[1]).resolve()))
def rx(s,n):
    out=b''
    while len(out)<n:
        v=s.recv(n-len(out))
        if not v:break
        out+=v
    return out
def open_proxy(port):
    c=socket.create_connection(('127.0.0.1',port),timeout=2);c.settimeout(2);return c
def auth(c,passwd=b'b'*64):
    # Split the greeting and auth frame intentionally.
    c.sendall(b'\x05');c.sendall(b'\x01\x02')
    assert rx(c,2)==b'\x05\x02'
    c.sendall(b'\x01\x20'+b'a'*32);c.sendall(b'\x40'+passwd)
    return rx(c,2)
def connect_frame(c,target):
    name=b'example.test'
    c.sendall(b'\x05\x01\x00\x03'+bytes([len(name)])+name+struct.pack('!H',target))
    return rx(c,10)
for run in range(3):
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0));listener.listen(2);target=listener.getsockname()[1]
        def echo():
            with listener.accept()[0] as x:
                x.sendall(x.recv(100))
        th=threading.Thread(target=echo,daemon=True);th.start()
        p=lib.lab_start();assert p>0
        try:
            with open_proxy(p) as bad:
                bad.sendall(b'\x05\x01\x00');assert rx(bad,2)==b'\x05\xff'
            with open_proxy(p) as bad:
                assert auth(bad,b'c'*64)==b'\x01\x01'
            assert lib.lab_protected()==lib.lab_bound()==lib.lab_resolved()==0
            with open_proxy(p) as c:
                assert auth(c)==b'\x01\x00'
                rep=connect_frame(c,target);assert rep[1]==0,rep
                c.sendall(b'Obhodus-loopback-check');assert rx(c,len(b'Obhodus-loopback-check'))==b'Obhodus-loopback-check'
            th.join(2);assert not th.is_alive()
            assert lib.lab_protected()==lib.lab_bound()==lib.lab_resolved()==1
            with open_proxy(p) as c:
                assert auth(c)==b'\x01\x00'
                c.sendall(b'\x05\x03\x00\x01\x00\x00\x00\x00\x00\x00')
                rep=rx(c,10);assert rep[1]!=0, rep
            lib.lab_revoke()
            with open_proxy(p) as c:
                assert auth(c)==b'\x01\x00'
                rep=connect_frame(c,target);assert rep[1]!=0,rep
            assert lib.lab_protected()==lib.lab_bound()==lib.lab_resolved()==1
        finally: lib.lab_stop()
        try:
            c=open_proxy(p);c.close();raise AssertionError('listener survived stop')
        except OSError:pass
print('PINNED BYEDPI SOCKS AUTH + TCP + DNS + UDP DENY + REVOKE + RESTART PASS')
