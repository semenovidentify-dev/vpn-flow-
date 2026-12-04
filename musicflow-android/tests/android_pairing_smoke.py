"""Android emulator smoke test using a synthetic MusicFlow HTTP service."""
import http.server, json, re, shlex, subprocess, threading, time, xml.etree.ElementTree as ET
from pathlib import Path
KEY="0123456789abcdef0123456789abcdef"
WRONG="f"*32
PKG="media.musicflow.remote"
requests=[]
heartbeats=[]
playback_active=False
commands=[]
SCRIPT="""const token=location.hash.slice(1)||sessionStorage.getItem('mf-key')||'';
if(token){sessionStorage.setItem('mf-key',token);history.replaceState(null,'',location.pathname)}
async function api(path){const r=await fetch('/api/'+path,{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error('HTTP '+r.status);return r.json()}
api('status').then(()=>document.getElementById('ready').textContent='MusicFlow test connected').catch(()=>document.getElementById('ready').textContent='Connection failed');
setInterval(()=>api('heartbeat').catch(()=>{}),500);
let online=true,pendingAction='',pending=null;
let timeline={position:47,duration:180,track:'test',playing:true,at:Date.now(),seek:true};
function drawTimeline(){}
function command(action){pending='fixture';pendingAction=action;}
function trackIdentity(t){return t?.id||'';}
function updateTimeline(s){timeline={...timeline,track:trackIdentity(s.track),playing:s.playing,position:Number.isFinite(s.progress)?s.progress:timeline.position};}
const checkTimeline=setInterval(()=>{if(!window.__mfVisualV2)return;clearInterval(checkTimeline);const sample=(progress,playing,id='test')=>updateTimeline({track:{id},progress,playing});
command('toggle');const frozen=timeline.position;sample(0,true);if(timeline.position!==frozen)throw Error('Stale playing zero');
sample(0,false);pending=null;pendingAction='';if(timeline.position!==frozen)throw Error('Pause jumped to zero');
sample(0,false);if(timeline.position!==frozen)throw Error('Repeated pause zero');
command('toggle');pending=null;pendingAction='';sample(48,true);if(timeline.position!==48)throw Error('Resume');
sample(0,false);pendingAction='seek';sample(0,false);pendingAction='';if(timeline.position!==0)throw Error('Explicit seek zero');
sample(47,true);sample(0,false);sample(0,false,'next');if(timeline.position!==0)throw Error('Track change');
document.getElementById('timeline-ready').textContent='Pause timeline verified';},100);
const layoutCheck=setInterval(()=>{const h=document.documentElement,b=document.querySelector('#player-screen .buttons');if(h.style.getPropertyValue('--shell-top')&&h.style.getPropertyValue('--shell-width')&&b&&b.style.getPropertyValue('margin').includes('auto')&&getComputedStyle(document.querySelector('.volume')).display==='none'&&document.getElementById('mf-native-controls')&&getComputedStyle(b).display==='grid'&&(()=>{const r=id=>document.getElementById(id).getBoundingClientRect(),p=b.querySelector('.primary').getBoundingClientRect(),a=r('repeat'),l=r('lyrics');return a.top>=p.bottom&&l.top>=p.bottom&&a.width>=47.5&&l.width>=47.5&&Math.abs((a.x+a.width/2+l.x+l.width/2)/2-(p.x+p.width/2))<2&&getComputedStyle(b.querySelector('.primary')).borderTopWidth==='0px';})()){document.getElementById('layout-ready').textContent='Native layout verified';clearInterval(layoutCheck);}},100);"""
class Server(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_POST(self):
        commands.append(self.path)
        self.send_error(404)
    def do_GET(self):
        path=self.path.split('?')[0]
        if path=="/api/heartbeat":
            if self.headers.get("Authorization")!="Bearer "+KEY:
                self.send_error(401);return
            heartbeats.append(time.monotonic())
            self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(b"{}");return
        if path=="/api/status":
            ok=self.headers.get("Authorization")=="Bearer "+KEY
            requests.append(200 if ok else 401)
            self.send_response(200 if ok else 401); self.send_header("Content-Type","application/json"); self.send_header("Cache-Control","no-store"); self.end_headers()
            self.wfile.write(json.dumps({"online":playback_active,"state":{"playing":True,"track":{"id":"fixture","title":"Remote test"},"duration":180,"progress":47,"volume":50} if playback_active else {}}).encode()); return
        if path=="/":
            self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.end_headers()
            self.wfile.write(b'<html><head><meta name="viewport" content="width=device-width"></head><body><h1 id="ready">Connecting</h1><section id="player-screen"><div class="buttons"><button id="repeat">Repeat</button><button data-action="previous">Previous</button><button class="primary" data-action="toggle">Play</button><button data-action="next">Next</button><button id="lyrics">Lyrics</button></div><div class="volume"><input type="range" id="volume" aria-label="Volume fixture"></div></section><p id="layout-ready"></p><p id="timeline-ready"></p><script src="/remote.js"></script></body></html>');return
        if path=="/remote.js":
            self.send_response(200);self.send_header("Content-Type","application/javascript");self.end_headers();self.wfile.write(SCRIPT.encode());return
        self.send_error(404)
def adb(*args):
    return subprocess.check_output(["adb",*args],text=True,timeout=30)
def shell(*args):
    return adb("shell"," ".join(shlex.quote(str(a)) for a in args))
def dump():
    path="/sdcard/musicflow-smoke.xml"
    shell("rm","-f",path)
    result=shell("uiautomator","dump",path)
    if "dumped to" not in result.lower():raise ET.ParseError("No fresh UI hierarchy")
    return ET.fromstring(shell("cat",path))
def wait_node(predicate,timeout=35):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        try:
            for n in dump().iter("node"):
                if predicate(n):return n
        except (subprocess.SubprocessError,ET.ParseError):pass
        time.sleep(.5)
    raise AssertionError("Expected UI element not found")
def tap(n):
    x1,y1,x2,y2=map(int,re.findall(r"\d+",n.attrib["bounds"]))
    shell("input","tap",(x1+x2)//2,(y1+y2)//2)
def screenshot(name):
    folder=Path("musicflow-screenshots"); folder.mkdir(exist_ok=True)
    (folder/(name+".png")).write_bytes(subprocess.check_output(["adb","exec-out","screencap","-p"],timeout=20))
def enter(value):
    wait_node(lambda n:n.get("class")=="android.widget.EditText")
    fields=[n for n in dump().iter("node") if n.get("class")=="android.widget.EditText"]
    assert len(fields)==1, "Expected exactly one pairing field"
    tap(fields[0]); shell("input","text",value)
    # Hide only if the IME is visible; otherwise Back could dismiss pairing.
    if "mInputShown=true" in shell("dumpsys","input_method"):shell("input","keyevent","4")
def permission_button(allow):
    suffixes=("permission_allow_button","permission_allow_foreground_only_button") if allow else ("permission_deny_button",)
    return wait_node(lambda n:any(n.get("resource-id","").endswith("/"+s) for s in suffixes))
def launch(clear=False,grant=True):
    shell("am","force-stop",PKG)
    if clear:
        shell("pm","clear",PKG)
        if grant and SDK>=37:shell("pm","grant",PKG,"android.permission.ACCESS_LOCAL_NETWORK")
    shell("am","start","-W","-n",PKG+"/.MainActivity")
def wait_requests(before,count=2,timeout=20):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if requests[before:].count(200)>=count:return
        time.sleep(.2)
    raise AssertionError("Expected fresh authorized requests; received "+str(requests[before:]))
def wait_saved(timeout=15):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        try:
            root=ET.fromstring(shell("run-as",PKG,"cat","shared_prefs/connection.xml"))
            fields={n.get("name"):n.text for n in root}
            if fields.get("origin")=="http://10.0.2.2:8765" and fields.get("key")==KEY:return
        except (subprocess.SubprocessError,ET.ParseError):pass
        time.sleep(.3)
    raise AssertionError("Pairing preferences not saved after WebView authorization")
SDK=int(shell("getprop","ro.build.version.sdk").strip())
server=http.server.ThreadingHTTPServer(("0.0.0.0",8765),Server)
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    if SDK>=37:
        launch(True,grant=False)
        before=len(requests)
        enter("http://10.0.2.2:8765/#"+KEY)
        tap(wait_node(lambda n:n.get("text","").lower()=="подключить"))
        screenshot("00-permission-request") if permission_button(False) is not None else None
        tap(permission_button(False))
        wait_node(lambda n:"Доступ к локальной сети" in n.get("text",""))
        assert len(requests)==before, "Denied permission must prevent network access"
        assert not any(n.get("text")=="Настройки доступа" for n in dump().iter("node")), "No extra settings button"
        screenshot("00-permission-denied")
        print("Android 17: permission request and denial verified",flush=True)
        launch(True,grant=False)
        before=len(requests)
        enter("http://10.0.2.2:8765/#"+KEY)
        tap(wait_node(lambda n:n.get("text","").lower()=="подключить"))
        tap(permission_button(True))
        wait_node(lambda n:"MusicFlow test connected" in n.get("text",""))
        wait_requests(before)
        wait_saved()
        print("Android 17: granting local network permission allows pairing",flush=True)
    else:
        print('API 36: Android 17 permission scenarios not applicable',flush=True)
    launch(True)
    wait_node(lambda n:n.get("text")=="Подключение")
    assert not any(n.get("text") in ("Отмена","Закрыть") for n in dump().iter("node")), "Pairing must not cancel to an empty player"
    assert not any("Скопируй ссылку" in n.get("text","") or n.get("text")=="Настройки доступа" for n in dump().iter("node")), "Minimal pairing form"
    screenshot("01-pairing")
    tap(wait_node(lambda n:n.get("class")=="android.widget.EditText"))
    time.sleep(.5)
    screenshot("01b-pairing-focused")
    enter("http://10.0.2.2:8765/#"+WRONG)
    tap(wait_node(lambda n:n.get("text","").lower()=="подключить"))
    wait_node(lambda n:"401" in n.get("text",""))
    assert 401 in requests
    screenshot("02-wrong-key")
    print("Incorrect key: HTTP 401 shown in native UI")
    launch(True)
    before=len(requests)
    enter("http://10.0.2.2:8765/#"+KEY)
    tap(wait_node(lambda n:n.get("text","").lower()=="подключить"))
    wait_node(lambda n:"MusicFlow test connected" in n.get("text",""))
    wait_requests(before)
    print("Valid link: native HTTP and WebView both authorized")
    wait_saved()
    assert not any(n.get("content-desc")=="Volume fixture" or n.get("class")=="android.widget.SeekBar" for n in dump().iter("node")), "Android WebView volume control must be hidden"
    wait_node(lambda n:"Native layout verified" in n.get("text",""))
    wait_node(lambda n:"Pause timeline verified" in n.get("text",""))
    screenshot("03-connected-fixture")
    before=len(requests)
    launch()
    wait_node(lambda n:"MusicFlow test connected" in n.get("text",""))
    wait_requests(before)
    wait_saved()
    screenshot("04-restart-fixture")
    print("Restart: saved pairing reused")
    def wait_heartbeat_after(before,timeout=12):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            if len(heartbeats)>before:return
            time.sleep(.2)
        raise AssertionError("Foreground WebView heartbeat did not resume")
    wait_heartbeat_after(len(heartbeats))
    shell("input","keyevent","KEYCODE_HOME")
    time.sleep(2) # Allow an already in-flight request to finish.
    count=len(heartbeats)
    time.sleep(3)
    assert len(heartbeats)==count,"Offscreen WebView must stop JS timer requests"
    shell("am","start","-W","-n",PKG+"/.MainActivity")
    wait_node(lambda n:"MusicFlow test connected" in n.get("text",""))
    wait_heartbeat_after(count)
    print("Lifecycle: background heartbeats stopped, foreground resumed")
    # Simulate the session Activity intent flags while returning from Home.
    # This fixture does not exercise the actual SystemUI media tile.
    shell("input","keyevent","KEYCODE_HOME")
    shell("am","start","-W","-a","android.intent.action.MAIN","-f","0x24000000","-n",PKG+"/.MainActivity")
    wait_node(lambda n:"MusicFlow test connected" in n.get("text",""))
    assert not any(n.get("text")=="Подключение" or n.get("class")=="android.widget.EditText" for n in dump().iter("node")), "Saved player must not reopen setup"
    screenshot("04b-notification-intent")
    print("Reentry with session intent flags keeps connected player")
    # Independent lifecycle test uses an actually active remote route, before
    # the separate full-UI swipe test. Home retains it; finishing the task via
    # Back releases the route without issuing a Mac playback command.
    playback_active=True
    launch()
    wait_node(lambda n:"MusicFlow test connected" in n.get("text",""))
    def session_present():
        listing=shell("cmd","media_session","list-sessions")
        return PKG in listing and "MusicFlow remote" in listing
    def wait_condition(check,description,timeout=20):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if check():return
            time.sleep(.25)
        raise AssertionError(description)
    wait_condition(session_present,"Active remote media session missing")
    shell("input","keyevent","KEYCODE_HOME")
    time.sleep(2)
    assert session_present(),"Home should retain remote playback controls"
    shell("am","start","-W","-n",PKG+"/.MainActivity")
    wait_node(lambda n:"MusicFlow test connected" in n.get("text",""))
    count=len(commands)
    shell("input","keyevent","KEYCODE_BACK")
    wait_condition(lambda:not session_present(),"Explicit close should release remote media session")
    wait_condition(lambda:"RemotePlaybackService" not in shell("dumpsys","activity","services",PKG),"Explicit close should stop remote service")
    assert len(commands)==count,"Closing controller must not send playback commands"
    print("Explicit close: remote session/service released; no playback command; Home retained controls")
    playback_active=False
    launch(True)
    before=len(requests)
    enter("http://10.0.2.2:8765/")
    tap(wait_node(lambda n:n.get("text","").lower()=="подключить"))
    wait_node(lambda n:"Ссылка неполная" in n.get("text",""))
    assert len(requests)==before, "Incomplete link must not trigger a network request"
    screenshot("05-incomplete-link")
    print("Incomplete link: clear validation error, no network request")
except Exception:
    screenshot("99-failure")
    raise
finally:server.shutdown()
