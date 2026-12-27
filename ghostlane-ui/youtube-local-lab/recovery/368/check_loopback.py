"""Authenticated host TCP fixture. All traffic stays on this runner's loopback."""
import ctypes
import os
import socket
import struct
import sys

lib = ctypes.CDLL(sys.argv[1])
lib.lab_revoke.restype = lib.lab_stop.restype = None
baseline = sys.argv[2] == '367'
assert baseline or sys.argv[2] == '368'
host = '127.0.0.1'
socket.setdefaulttimeout(3)

def exact(s, n):
    out = bytearray()
    while len(out) < n:
        b = s.recv(n - len(out))
        assert b, len(out)
        out.extend(b)
    return bytes(out)

def authenticate(port):
    s = socket.create_connection((host, port))
    s.sendall(b'\x05\x01\x02')
    assert exact(s, 2) == b'\x05\x02'
    auth = b'\x01\x20' + b'a'*32 + b'\x40' + b'b'*64
    for part in (auth[:1], auth[1:19], auth[19:]):
        s.sendall(part)
    assert exact(s, 2) == b'\x01\x00'
    return s

def tcp(port, server):
    s = authenticate(port)
    s.sendall(b'\x05\x01\x00\x03\x0cexample.test' + struct.pack('!H',server.getsockname()[1]))
    remote = server.accept()[0]
    h = exact(s, 4)
    assert h[:2] == b'\x05\x00', h
    exact(s, {1:6,4:18}[h[-1]])
    return s, remote

def observe(port):
    with socket.socket() as server:
        server.bind((host, 0))
        server.listen(2)
        a,b = tcp(port,server)
        c,d = tcp(port,server)
        with a,b,c,d:
            for x,y in [(a,b),(b,a),(c,d),(d,c)]:
                x.sendall(b'positive')
                assert exact(y,8)==b'positive'
            assert lib.lab_protected()==lib.lab_bound()==lib.lab_resolved()==2
            lib.lab_revoke()
            for x,y in [(a,b),(d,c)]:
                try:
                    x.sendall(b'paused')
                    observed = y.recv(6)
                except (ConnectionResetError,BrokenPipeError):
                    observed = b''
                assert observed == (b'paused' if baseline else b''), observed
            assert lib.lab_protected()==lib.lab_bound()==lib.lab_resolved()==2

count = len(os.listdir('/proc/self/fd'))
for i in range(10):
    port=lib.lab_start()
    assert port > 0
    try:
        observe(port)
    finally:
        lib.lab_stop()
        lib.lab_stop()
    with socket.socket() as probe:
        assert probe.connect_ex((host,port))!=0
assert len(os.listdir('/proc/self/fd'))==count
print("REVOKE_TCP", sys.argv[2],"before=20 after="+("20" if baseline else "0"), "stop_cycles=10 fds_delta=0")
