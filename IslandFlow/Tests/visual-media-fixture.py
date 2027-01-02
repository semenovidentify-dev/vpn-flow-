#!/usr/bin/env python3
# Exact synthetic Chrome Native Messaging state, hosted clean runner only.
# No audio, no web request, no private notification or personal media.
import base64, json, os, socket, struct, sys, time
assert os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted"
art=base64.b64encode(open(sys.argv[1],"rb").read()).decode()
assert len(art)<=2800 and art.startswith("/9j/")
sock="/tmp/islandflow-chrome-%d/media.sock"%os.getuid()
s=socket.socket(socket.AF_UNIX)
for i in range(50):
    try:s.connect(sock);break
    except OSError:time.sleep(.1)
else:raise RuntimeError("native listener absent")
def exact(n):
    b=b""
    while len(b)<n:
        v=s.recv(n-len(b))
        if not v:raise EOFError()
        b+=v
    return b
ready=json.loads(exact(struct.unpack("<I",exact(4))[0]))
assert ready["type"]=="ready"
message={"type":"state","title":"Северное сияние","artist":"Синтетический тест","playing":True,"position":42,"duration":180,"canToggle":True,"canSeek":True,"canNext":True,"canPrevious":True,"session":"motion-fixture","art":art}
wire=json.dumps(message,ensure_ascii=False).encode()
assert len(wire)<=4096
try:
    while True:
        s.sendall(struct.pack("<I",len(wire))+wire)
        time.sleep(3)
except OSError:pass
