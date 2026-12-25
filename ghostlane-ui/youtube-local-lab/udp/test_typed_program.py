"""Typed program acceptance, real TLS handshake and UDP relay on loopback.
This does not test YouTube, ISP DPI, Android Wi-Fi selection or battery.
"""
import ctypes as C, socket, struct, ssl, threading, tempfile, subprocess, sys
from pathlib import Path
lib=C.CDLL(str(Path(sys.argv[1]).resolve()))
class Step(C.Structure):
    _fields_=[('op',C.c_uint8),('bytes',C.c_uint8),('anchor',C.c_uint8)]
class Program(C.Structure):
    _fields_=[('steps',Step*11),('count',C.c_size_t),('udp_fake',C.c_uint8)]
lib.lab_start_program.argtypes=[C.POINTER(Program)]
def profile(steps,fake=0):
    p=Program();p.count=len(steps);p.udp_fake=fake
    for i,step in enumerate(steps):p.steps[i]=Step(*step)
    return p
def rx(s,n):
    out=b''
    while len(out)<n:
        v=s.recv(n-len(out))
        if not v:break
        out+=v
    return out
def control(port):
    c=socket.create_connection(('127.0.0.1',port),timeout=4)
    c.sendall(b'\x05\x01\x02')
    assert rx(c,2)==b'\x05\x02'
    c.sendall(b'\x01\x20'+b'a'*32+b'\x40'+b'b'*64)
    assert rx(c,2)==b'\x01\x00'
    return c
for p in [profile([]),profile([(3,1,0)]),profile([(0,0,0)]),profile([(0,65,0)]),
          profile([(0,1,4)]),profile([(0,1,0)],2)]:
    assert lib.lab_start_program(C.byref(p))<0
with tempfile.TemporaryDirectory() as d:
    cert=Path(d)/'cert.pem';key=Path(d)/'key.pem'
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(key),
                    '-out',str(cert),'-days','1','-subj','/CN=fixture.test'],check=True,capture_output=True)
    serverctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);serverctx.load_cert_chain(cert,key)
    clientctx=ssl.create_default_context(cafile=str(cert))
    # Synthetic profiles, not copies of third-party strategy rows.
    profiles=[(0,profile([(0,1,0)])),(0,profile([(1,5,1),(0,3,2)],1)),(0,profile([(0,1,0),(2,2,1)],1))]
    if len(sys.argv)>2:
        import re,hashlib
        raw=Path(sys.argv[2]).read_bytes()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()=="5863122486bcf938c51dfb15e52afd13386076b9"
        compatible=[]
        for row,line in enumerate(raw.decode("ascii").splitlines(),1):
            steps=[];fake=0
            tokens=line.split(" ")
            if len(line)>512 or not 1<=len(tokens)<=12:continue
            for token in tokens:
                if token=="-a1" and not fake:fake=1;continue
                m=re.fullmatch(r"-([srd])([1-9]|[1-5][0-9]|6[0-4])(?:\+s([mse])?)?",token)
                if not m:break
                op,n,anchor=m.groups()
                steps.append(("srd".index(op),int(n),0 if "+" not in token else {None:1,"s":1,"m":2,"e":3}[anchor]))
            else:
                if 1<=len(steps)<=11:
                    compatible.append(row);profiles.append((row,profile(steps,fake)))
        assert compatible==[11,12,14,25,30,35,48,58,60],compatible
    for row,p in profiles:
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0));listener.listen(1);listener.settimeout(4)
            errors=[]
            def serve():
                try:
                    c,_=listener.accept();c.settimeout(4)
                    with serverctx.wrap_socket(c,server_side=True) as tls:
                        assert rx(tls,4)==b'ping';tls.sendall(b'pong')
                except Exception as e:errors.append(str(e))
            th=threading.Thread(target=serve);th.start()
            port=lib.lab_start_program(C.byref(p));assert port>0
            try:
                c=control(port)
                c.sendall(b'\x05\x01\x00\x01'+socket.inet_aton('127.0.0.1')+struct.pack('!H',listener.getsockname()[1]))
                r=rx(c,10); assert r[1]==0,r
                with clientctx.wrap_socket(c,server_hostname='fixture.test') as tls:
                    tls.sendall(b'ping');assert rx(tls,4)==b'pong'
                th.join(5);assert not th.is_alive() and not errors,errors
                assert lib.lab_bound()==lib.lab_protected()==1
                if row:print(f'Actual v.1.8.3 row {row}: local TLS PASS')
            finally:lib.lab_stop()
print("TYPED NATIVE PROGRAM: bounded enums, rejected invalid values, real TLS split/record/disorder handshake PASS")
# Fake count is not silently stripped: on loopback the one upstream decoy
# arrives, followed by the real datagram. Restrict to one request for this test.
p=profile([(0,1,0)],1)
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as target, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as client:
    target.bind(('127.0.0.1',0));target.settimeout(1)
    client.bind(('127.0.0.1',0));client.settimeout(1)
    port=lib.lab_start_program(C.byref(p));assert port>0
    try:
        with control(port) as c:
            c.sendall(b'\x05\x03\x00\x01'+socket.inet_aton('127.0.0.1')+struct.pack('!H',client.getsockname()[1]))
            r=rx(c,10); assert r[:4]==b'\x05\x00\x00\x01',r
            relay=('127.0.0.1',struct.unpack('!H',r[8:10])[0])
            header=b'\x00\x00\x00\x01'+socket.inet_aton('127.0.0.1')+struct.pack('!H',target.getsockname()[1])
            client.sendto(header+b'real-test-payload',relay)
            a,addr=target.recvfrom(1024)
            b,addr2=target.recvfrom(1024)
            assert a!=b'real-test-payload' and b==b'real-test-payload' and addr==addr2
            target.sendto(b'reply',addr)
            assert client.recvfrom(1024)[0]==header+b'reply'
    finally:lib.lab_stop()
print("TYPED NATIVE PROGRAM: one upstream fake UDP datagram plus real payload and authenticated reply PASS")
