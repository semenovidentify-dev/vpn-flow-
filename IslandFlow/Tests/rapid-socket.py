import os,subprocess,struct,json,time,select
APP,PID,probe,E=(os.environ[k] for k in ("APP","PID","probe","E"))
socket="/tmp/islandflow-chrome-"+str(os.getuid())+"/media.sock"
binpath=APP+"/Contents/MacOS/IslandFlow";origin="chrome-extension://amdcpdjaeefeanbfhldhmngcadeijgne/"
def call(*args):return subprocess.check_output([probe,*map(str,args)],text=True).strip()
def rect():
 w=call("window",PID).splitlines()
 return list(map(float,w[0].split())) if w else None
def wait(fn,s=8):
 until=time.monotonic()+s
 while time.monotonic()<until:
  if fn():return
  time.sleep(.15)
 raise AssertionError("timed out rapid cycle")
def compact():
 r=rect();return r is not None and r[3]==36
def expanded():
 r=rect();return r is not None and r[3]==216
def host():
 p=subprocess.Popen([binpath,origin],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 assert select.select([p.stdout],[],[],5)[0],"ready timeout"
 n=struct.unpack("<I",p.stdout.read(4))[0];assert json.loads(p.stdout.read(n))=={"type":"ready"}
 b=json.dumps({"type":"state","title":"Synthetic rapid fixture","artist":"CI","playing":True,"position":1,"duration":20,"canToggle":True}).encode()
 p.stdin.write(struct.pack("<I",len(b))+b);p.stdin.flush();return p
def hide():
 try:call("context",PID,"Скрыть и приостановить опрос")
 except subprocess.CalledProcessError:
  time.sleep(.3);rows=[list(map(float,x.split())) for x in call("all",PID).splitlines()]
  menu=next(r for r in rows if r[1]<25 and r[2]>120 and r[3]>100)
  call("click",menu[0]+menu[2]/2,menu[1]+36)
def snapshot():
 line=subprocess.check_output(["ps","-p",PID,"-o","time=,rss="],text=True).strip()
 return line
print("before rapid cycles",snapshot())
for i in range(6):
 p=host()
 try:
  if expanded():
   x,y,w,h=rect();call("click",x+328,y+40)
  wait(compact);time.sleep(.22)
  hide();wait(lambda:not rect() and not os.path.exists(socket))
  assert p.wait(timeout=5)==0
  call("status",PID);wait(lambda:os.path.exists(socket) and expanded())
  print("PASS: hide/reopen",i+1,flush=True)
 finally:
  if p.poll() is None:p.terminate();p.wait(timeout=5)
  p.stdin.close()
p=host()
if expanded():
 x,y,w,h=rect();call("click",x+328,y+40)
wait(compact);p.stdin.close();p.wait(timeout=5);wait(lambda:not rect())
print("after rapid cycles",snapshot())
print("PASS: six rapid native listener hides/reopens, no stale descriptor/host")
