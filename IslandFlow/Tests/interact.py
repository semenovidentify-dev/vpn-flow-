"""Hosted Mac GUI test. Actual application, simulated Chrome host input, TextEdit via LaunchServices."""
import os,subprocess as sp,threading,select,struct,base64,time,json,signal
from pathlib import Path
assert os.environ["RUNNER_ENVIRONMENT"]=="github-hosted"
E,APP,probe,mode,original=[os.environ[k] for k in ("E","APP","probe","mode","originalMode")]
def run(*a):return sp.check_output(list(map(str,a)),text=True).strip()
def call(*args):return run(probe,*args)
def rect():
 lines=call("window",pid).splitlines()
 return list(map(float,lines[0].split())) if lines else []
def until(test,timeout=8):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  if test():return
  time.sleep(.09)
 raise AssertionError(("timeout",rect()))
def isH(h):
 r=rect();return r and r[3]==h
def size(h):
 until(lambda:isH(h));time.sleep(.32);r=rect()
 assert r[3]==h,r
 return r
def click(x,y):
 r=rect();call("click",x+r[0],y+r[1])
def snap(tag):
 call("move",12,405);time.sleep(.22)
 r=rect();cx=int(r[0]+r[2]/2)
 run("screencapture","-x","-R",f"{cx-270},0,540,315",f"{E}/{tag}.png")
def send(m):
 b=json.dumps(m,ensure_ascii=False).encode()
 host.stdin.write(struct.pack("<I",len(b))+b);host.stdin.flush()
def recv():
 assert select.select([host.stdout],[],[],5)[0]
 n=struct.unpack("<I",host.stdout.read(4))[0];return json.loads(host.stdout.read(n))
def quit_app():
 os.kill(int(pid),signal.SIGTERM)
 time.sleep(1.0)
def launch():
 global pid
 run("open","-n",APP);time.sleep(1.3)
 pid=run("pgrep","-x","IslandFlow")
 assert pid.isdecimal() and not rect(),pid
 print("PASS idle",pid)
host=back=editor=pid=None
fixture=dict(type="state",title="Северное сияние",artist="Island Flow · локальный тест",playing=True,position=31,duration=186,session="screen-A",canToggle=True,canSeek=True,canNext=True,canPrevious=True,art=base64.b64encode(Path(E+"/test-cover.jpg").read_bytes()).decode())
assert len(fixture["art"])<=2800
stop=threading.Event()
def beat():
 while not stop.wait(4):send(fixture)
try:
 launch()
 host=sp.Popen([APP+"/Contents/MacOS/IslandFlow","chrome-extension://amdcpdjaeefeanbfhldhmngcadeijgne/"],stdin=sp.PIPE,stdout=sp.PIPE)
 assert recv()=={"type":"ready"}
 send(fixture);threading.Thread(target=beat,daemon=True).start()
 r=size(36);cx=r[0]+104;top=r[1]
 for theme in ("light","dark"):
  back=sp.Popen([os.environ["RUNNER_TEMP"]+"/backdrop",theme],stdout=sp.PIPE,text=True)
  print(back.stdout.readline().strip());assert "READY" in back.stdout.readline()
  time.sleep(.6)
  snap(theme+"-compact")
  video=sp.Popen(["screencapture","-x","-v","-V","7","-R",f"{int(cx)-270},0,540,315",f"{E}/{theme}.mov"])
  time.sleep(.85);click(90,18);size(216);snap(theme+"-expanded")
  time.sleep(.3);fixture.update(title="Белые ночи",artist="Island Flow · макет очереди",session="B"+theme,position=0);send(fixture)
  time.sleep(1);click(328,38);size(36);call("move",12,405)
  assert video.wait(timeout=12)==0
  back.terminate();back.wait();back=None
  fixture.update(title="Северное сияние",artist="Island Flow · локальный тест",session="A"+theme,position=31);send(fixture)
 click(98,18);size(216)
 assert sp.call(["pgrep","-x","TextEdit"],stdout=sp.DEVNULL)!=0
 clip=sp.Popen(["screencapture","-x","-v","-V","8","-R",f"{int(cx)-270},0,540,315",f"{E}/events.mov"])
 time.sleep(.65);run("open","-n","-g","-a","TextEdit")
 size(72);editor=int(run("pgrep","-x","TextEdit"));snap("launch")
 click(90,33);size(112);snap("details")
 os.kill(editor,signal.SIGTERM);editor=None
 time.sleep(.6);size(112);snap("queued")
 click(319,37);size(72);snap("quit")
 click(285,36);size(216);snap("restored")
 assert clip.wait(timeout=12)==0
 print("PASS launch / expand / queue / dismiss / music restored with same socket")
 run("open","-n","-g","-a","TextEdit");size(72)
 editor=int(run("pgrep","-x","TextEdit"));size(216)
 print("PASS auto-dismiss on active playback")
 os.kill(editor,signal.SIGTERM);editor=None;size(72);click(285,36);size(216)
 click(328,38);size(36)
 rapid=sp.Popen(["screencapture","-x","-v","-V","4","-R",f"{int(cx)-270},0,540,315",f"{E}/rapid.mov"])
 time.sleep(.7);call("burst",cx-28,top+18);time.sleep(.7)
 print("Rapid endpoint",rect());assert isH(36)
 assert rapid.wait(timeout=8)==0
 print("PASS eight clicks at 103 ms spacing")
 r=size(36);call("drag",r[0]+192,r[1]+18,cx+222,top+168)
 moved=size(36);print("Drag compact",r,moved)
 assert abs(moved[1]-r[1]-150)<4 and moved[0]>r[0]+90
 click(80,18);r=size(216)
 call("drag",r[0]+180,r[1]+8,12,top+11)
 r=size(216);print("Snap",r);assert r[0]<=10 and r[1]==top
 call("drag",r[0]+180,r[1]+8,cx+77,top+189)
 moved=size(216);print("Drag expanded",moved)
 assert not select.select([host.stdout],[],[],.3)[0],"drag triggered playback command"
 print("PASS no player command during drag")
 stop.set();host.stdin.close();host.wait(timeout=6);host=None
 quit_app();launch();call("status",pid)
 again=size(216);print("Relaunched",again)
 assert all(abs(a-b)<2 for a,b in zip(moved,again))
 print("PASS saved placement, cold start without stale item")
 print("Mode switch result",run(mode,"set",original));time.sleep(2);print("Rescaled",call("permissions"),rect())
 assert isH(216)
 call("move",10,400);time.sleep(.3)
 run("screencapture","-x",f"{E}/rescaled.png")
finally:
 stop.set()
 if host:host.terminate()
 if back:back.terminate()
 if editor:os.kill(editor,signal.SIGTERM)
 if pid:sp.call(["kill",pid])

