import http.server, json, os, sys, threading, time
from pathlib import Path
log=Path(sys.argv[1]); mode=Path(sys.argv[2]); token=os.environ["ISLAND_SMOKE_TOKEN"]
lock=threading.Lock()
state={"track":{"title":"CI Music Flow","artist":"Synthetic test track"},"playing":True,"progress":35,"duration":120,"volume":45}
last_result=None; sequence=0
def record(r):
    with lock,log.open("a",encoding="utf-8") as f:
        f.write(json.dumps({"t":time.monotonic(),**r})+"\n")
def current_mode():
    try: return mode.read_text().strip()
    except OSError: return "online"
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def reply(self,body,code=200):
        b=json.dumps(body).encode()
        self.send_response(code);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(b)));self.end_headers()
        try: self.wfile.write(b)
        except (BrokenPipeError,ConnectionResetError): pass
    def authorized(self): return self.headers.get("Authorization")=="Bearer "+token
    def do_GET(self):
        valid=self.authorized(); m=current_mode(); result=None if m=="hold" else last_result
        record({"method":"GET","path":self.path,"authorized":valid,"mode":m,"result":result,"playing":state["playing"]})
        if not valid or m=="denied": return self.reply({"error":"bad test token"},401)
        if self.path!="/api/status": return self.reply({},404)
        if m=="stall": time.sleep(5)
        self.reply({"online":m!="offline","state":({"track":{},"playing":True} if m=="idle" else state),"result":result})
    def do_POST(self):
        global last_result,sequence
        valid=self.authorized()
        body=json.loads(self.rfile.read(int(self.headers.get("Content-Length","0"))) or b"{}")
        record({"method":"POST","path":self.path,"authorized":valid,"mode":current_mode(),"body":body})
        if not valid: return self.reply({},401)
        if self.path!="/api/command" or body.get("action") not in {"toggle","next","previous"} or body.get("value",1) is not None: return self.reply({},400)
        sequence+=1
        if body["action"]=="toggle": state["playing"]=not state["playing"]
        else: state["track"]["title"]="Mock "+body["action"]
        last_result={"id":"telemetry-"+str(sequence),"ok":True,"error":None}
        self.reply({"id":last_result["id"]})
http.server.ThreadingHTTPServer(("127.0.0.1",8766),Handler).serve_forever()
