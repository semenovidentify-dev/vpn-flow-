"""Actual local TLS byte-transfer for the one-shot signal, never external YouTube playback."""
import ctypes,socket,ssl,subprocess,tempfile,threading,struct,sys
from pathlib import Path
lib=ctypes.CDLL(str(Path(sys.argv[1]).resolve()))
def rx(s,n):
    out=b''
    while len(out)<n:
        v=s.recv(n-len(out))
        if not v:break
        out+=v
    return out
with tempfile.TemporaryDirectory() as d:
    cert=Path(d)/'cert.pem';key=Path(d)/'key.pem'
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(key),
                    '-out',str(cert),'-days','1','-subj','/CN=media.googlevideo.com',
                    '-addext','subjectAltName=DNS:media.googlevideo.com,DNS:example.test'],check=True,capture_output=True)
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain(cert,key)
    clientctx=ssl.create_default_context(cafile=str(cert))
    blob=b'x'*320000
    for host,arm,expect in [('media.googlevideo.com',False,0),('example.test',True,0),('media.googlevideo.com',True,1)]:
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0));listener.listen(1);listener.settimeout(4)
            errors=[]
            def serve():
                try:
                    c,_=listener.accept();c.settimeout(4)
                    with context.wrap_socket(c,server_side=True) as tls:
                        assert rx(tls,4)==b'ping';tls.sendall(blob)
                except Exception as e:errors.append(str(e))
            th=threading.Thread(target=serve);th.start()
            lib.lab_arm_media()
            if not arm:lib.lab_cancel_media()
            p=lib.lab_start();assert p>0
            try:
                c=socket.create_connection(('127.0.0.1',p),timeout=4)
                c.sendall(b'\x05\x01\x02');assert rx(c,2)==b'\x05\x02'
                c.sendall(b'\x01\x20'+b'a'*32+b'\x40'+b'b'*64);assert rx(c,2)==b'\x01\x00'
                h=host.encode()
                c.sendall(b'\x05\x01\x00\x03'+bytes([len(h)])+h+struct.pack('!H',listener.getsockname()[1]))
                r=rx(c,10);assert r[1]==0,r
                with clientctx.wrap_socket(c,server_hostname=host) as tls:
                    tls.sendall(b'ping');assert rx(tls,len(blob))==blob
                th.join(5);assert not th.is_alive() and not errors,errors
                assert lib.lab_media_count()==expect,(host,arm,lib.lab_media_count())
            finally:lib.lab_cancel_media();lib.lab_stop()
print("PASS: actual TLS authenticated local probe evidence, non-media host and disabled probe do not trigger")
