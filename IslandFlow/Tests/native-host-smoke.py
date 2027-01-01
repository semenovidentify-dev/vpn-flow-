import os,subprocess,struct,json,time,select,threading
E,APP,PID,probe=(os.environ[k] for k in ("E","APP","PID","probe"))
def call(*args):return subprocess.check_output([probe,*map(str,args)],text=True).strip()
def rect():
 s=call("window",PID).splitlines()
 return list(map(float,s[0].split())) if s else None
def compact():
 r=rect();return r is not None and r[3]==36
def expanded():
 r=rect();return r is not None and r[3]==216
def wait(fn,s=8):
 until=time.monotonic()+s
 while time.monotonic()<until:
  if fn():return
  time.sleep(.15)
 raise AssertionError("timed out actual native host panel")
def send(p,m):
 b=json.dumps(m).encode();p.stdin.write(struct.pack("<I",len(b))+b);p.stdin.flush()
def recv(p,s=5):
 assert select.select([p.stdout],[],[],s)[0],"native host did not respond"
 n=struct.unpack("<I",p.stdout.read(4))[0];assert 0<n<4097
 return json.loads(p.stdout.read(n))
binpath=APP+"/Contents/MacOS/IslandFlow";origin="chrome-extension://amdcpdjaeefeanbfhldhmngcadeijgne/"
wrong=subprocess.run([binpath,"chrome-extension://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/"],capture_output=True,timeout=4)
assert wrong.returncode==2 and not wrong.stdout
bad=subprocess.Popen([binpath,origin],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
assert recv(bad)=={"type":"ready"}
send(bad,{"type":"bad","secret":"synthetic sentinel"});bad.stdin.close();bad.wait(timeout=5)
wait(lambda:not rect());print("PASS: unrelated host origin and malformed schema rejected without showing media")
p=subprocess.Popen([binpath,origin],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
state={"type":"state","title":"Synthetic native host","artist":"Test","playing":True,"position":1,"duration":20,"canToggle":True}
try:
 assert recv(p)=={"type":"ready"}
 send(p,state);wait(compact);time.sleep(.5)
 print('DIRECT COMPACT',rect(),call('all',PID),flush=True)
 subprocess.run(['screencapture','-x',E+'/direct-compact-screen.png'])
 pulse_stop=threading.Event()
 def pulse():
  while not pulse_stop.wait(3):
   try:send(p,state)
   except:break
 threading.Thread(target=pulse,daemon=True).start()
 x,y,w,h=rect();call("click",x+w/2,y+h/2);time.sleep(.6)
 print('AFTER COMPACT CLICK',rect(),call('all',PID),flush=True)
 subprocess.run(['screencapture','-x',E+'/direct-after-click.png'])
 wait(expanded);time.sleep(.4)
 x,y,w,h=rect();call("click",x+180,y+122)
 command=recv(p);assert command["action"]=="toggle"
 pulse_stop.set()
 send(p,{**state,"playing":False,"reply":{"id":command["id"],"ok":True}})
 call("click",x+328,y+38);call("move",15,400);time.sleep(.6)
 print("PASS: actual native host Unix socket ready, app metadata panel, command + ACK over same framed pipe")
finally:
 if 'pulse_stop' in globals():pulse_stop.set()
 p.stdin.close();p.wait(timeout=5)
wait(lambda:not rect())
print("PASS: actual native host disconnect clears compact island")
