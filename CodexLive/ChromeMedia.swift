import AppKit
import Combine
import Darwin
import Foundation

private let chromeID="amdcpdjaeefeanbfhldhmngcadeijgne"
private let chromeOrigin="chrome-extension://"+chromeID+"/"
private let hostName="media.semenov.islandflow.chrome"
private let socketDirectory="/tmp/islandflow-chrome-\(getuid())"
private let socketPath=socketDirectory+"/media.sock"

enum ChromeSetup {
    static var manifest:URL {FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/Google/Chrome/NativeMessagingHosts/\(hostName).json")}
    private static func ownedManifest(_ m:URL)throws->[String:Any]? {
        var st=stat()
        if lstat(m.path,&st) != 0 {
            if errno==ENOENT{return nil}
            throw CocoaError(.fileReadNoPermission)
        }
        guard st.st_uid==getuid(),(st.st_mode&S_IFMT)==S_IFREG,st.st_nlink==1,st.st_size<=4096 else{throw CocoaError(.fileWriteNoPermission)}
        let data=try Data(contentsOf:m)
        guard let value=try JSONSerialization.jsonObject(with:data) as? [String:Any],
              value["name"] as? String==hostName,value["allowed_origins"] as? [String]==[chromeOrigin],
              value["type"] as? String=="stdio",let path=value["path"] as? String,path.hasPrefix("/") else{throw CocoaError(.fileWriteNoPermission)}
        return value
    }
    private static func writeManifest(_ m:URL,executable:URL)throws {
        try FileManager.default.createDirectory(at:m.deletingLastPathComponent(),withIntermediateDirectories:true)
        let data=try JSONSerialization.data(withJSONObject:["name":hostName,"description":"Island Flow local media","path":executable.path,"type":"stdio","allowed_origins":[chromeOrigin]],options:[.prettyPrinted,.sortedKeys])
        try data.write(to:m,options:.atomic);chmod(m.path,0o600)
    }
    private static func knownIslandExecutable(_ path: String) -> Bool {
        let url = URL(fileURLWithPath:path)
        guard Array(url.pathComponents.suffix(4)) == ["IslandFlow.app","Contents","MacOS","IslandFlow"],
              FileManager.default.isExecutableFile(atPath:path) else { return false }
        let app = url.deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        return Bundle(url: app)?.bundleIdentifier == "media.semenov.islandflow"
    }
    static func isCurrentRegistration() -> Bool {
        guard let executable = Bundle.main.executableURL,
              let value = try? ownedManifest(manifest) else { return false }
        return value["path"] as? String == executable.path
    }
    static func claimExisting() throws -> String {
        guard let executable = Bundle.main.executableURL,
              let prior = try ownedManifest(manifest),
              let previous = prior["path"] as? String else { throw CocoaError(.fileNoSuchFile) }
        if previous == executable.path { return previous }
        // Only migrate the explicitly installed, original Island Flow native host.
        guard knownIslandExecutable(previous) else { throw CocoaError(.fileWriteNoPermission) }
        try writeManifest(manifest, executable: executable)
        return previous
    }
    static func restoreExisting(previous: String) throws {
        guard let current = Bundle.main.executableURL,
              let prior = try ownedManifest(manifest),
              prior["path"] as? String == current.path,
              knownIslandExecutable(previous) else { throw CocoaError(.fileWriteNoPermission) }
        try writeManifest(manifest, executable: URL(fileURLWithPath: previous))
    }

}

enum ChromeFrame {
    static func encode(_ data:Data)->Data? {
        guard !data.isEmpty,data.count<=4096 else{return nil}
        var n=UInt32(data.count).littleEndian
        var result=Data(bytes:&n,count:4);result.append(data);return result
    }
    static func readExact(_ fd:Int32,_ count:Int)->Data? {
        var result=Data(count:count)
        let ok=result.withUnsafeMutableBytes{(buffer:UnsafeMutableRawBufferPointer)->Bool in
            guard let start=buffer.baseAddress else{return false}
            var offset=0
            while offset<count {
                let n=Darwin.read(fd,start.advanced(by:offset),count-offset)
                if n<0 && errno==EINTR{continue};if n<=0{return false};offset += n
            };return true
        };return ok ? result:nil
    }
    static func read(_ fd:Int32)->Data? {
        guard let header=readExact(fd,4) else{return nil}
        let n=header.enumerated().reduce(UInt32(0)){$0 | (UInt32($1.element) << UInt32(8*$1.offset))}
        guard n>0,n<=4096 else{return nil}
        return readExact(fd,Int(n))
    }
    static func write(_ fd:Int32,_ data:Data)->Bool {
        guard let framed=encode(data) else{return false}
        return framed.withUnsafeBytes{(buffer:UnsafeRawBufferPointer)->Bool in
            guard let start=buffer.baseAddress else{return false}
            var offset=0
            while offset<framed.count {
                let n=Darwin.write(fd,start.advanced(by:offset),framed.count-offset)
                if n<0 && errno==EINTR{continue};if n<=0{return false};offset += n
            };return true
        }
    }
}
private enum LocalChromeSocket {
    static func safeDirectory()->Bool {
        if mkdir(socketDirectory,0o700) != 0 && errno != EEXIST{return false}
        var st=stat()
        guard lstat(socketDirectory,&st)==0, st.st_uid==getuid(),
              (st.st_mode & S_IFMT)==S_IFDIR, (st.st_mode & 0o077)==0 else{return false}
        return true
    }
    static func fd()->Int32 {
        let f=socket(AF_UNIX,SOCK_STREAM,0)
        if f>=0 {
            var one:Int32=1;setsockopt(f,SOL_SOCKET,SO_NOSIGPIPE,&one,socklen_t(MemoryLayout<Int32>.size))
            var timeout=timeval(tv_sec:1,tv_usec:0);setsockopt(f,SOL_SOCKET,SO_SNDTIMEO,&timeout,socklen_t(MemoryLayout<timeval>.size))
        };return f
    }
    static func address(_ operation:(UnsafePointer<sockaddr>,socklen_t)->Int32)->Int32 {
        var a=sockaddr_un()
        a.sun_family=sa_family_t(AF_UNIX)
        let bytes=Array(socketPath.utf8CString)
        guard bytes.count <= MemoryLayout.size(ofValue:a.sun_path) else{return -1}
        withUnsafeMutableBytes(of:&a.sun_path){dst in for (i,b) in bytes.enumerated(){dst[i]=UInt8(bitPattern:b)}}
        a.sun_len=UInt8(MemoryLayout<sockaddr_un>.size)
        return withUnsafePointer(to:&a){$0.withMemoryRebound(to:sockaddr.self,capacity:1){operation($0,socklen_t(MemoryLayout<sockaddr_un>.size))}}
    }
    static func peerOK(_ f:Int32)->Bool {var uid:uid_t=0,gid:gid_t=0;return getpeereid(f,&uid,&gid)==0&&uid==getuid()}
    static func connectToApp()->Int32 {
        guard safeDirectory() else{return -1};let f=fd();guard f>=0 else{return -1}
        guard address({Darwin.connect(f,$0,$1)})==0,peerOK(f) else{close(f);return -1}
        return f
    }
    static func listener()->Int32 {
        guard safeDirectory() else{return -1}
        // Never unlink the socket of a running instance.
        let old=connectToApp();if old>=0{close(old);return -1}
        var st=stat()
        if lstat(socketPath,&st)==0 {guard st.st_uid==getuid(),(st.st_mode & S_IFMT)==S_IFSOCK else{return -1};unlink(socketPath)}
        let f=fd();guard f>=0 else{return -1}
        guard address({Darwin.bind(f,$0,$1)})==0 else{close(f);return -1}
        chmod(socketPath,0o600)
        guard listen(f,2)==0 else{close(f);unlink(socketPath);return -1};return f
    }
}
enum ChromeNativeHost {
    static func run(origin:String)->Never {
        guard origin==chromeOrigin || origin==String(chromeOrigin.dropLast()) else{exit(2)}
        let f=LocalChromeSocket.connectToApp();guard f>=0 else{exit(3)}
        DispatchQueue.global(qos:.utility).async {
            while let data=ChromeFrame.read(f),ChromeFrame.write(STDOUT_FILENO,data){}
            shutdown(f,SHUT_RDWR);exit(0)
        }
        while let data=ChromeFrame.read(STDIN_FILENO),ChromeFrame.write(f,data){}
        shutdown(f,SHUT_RDWR);close(f);exit(0)
    }
}
struct ChromeSnapshot:Decodable {
    let type:String
    let protocolVersion:Int?
    let title:String
    let artist:String
    let playing:Bool
    let position:Double?
    let duration:Double?
    let canToggle:Bool
    let canNext:Bool?
    let canPrevious:Bool?
    let canSeek:Bool?
    let session:String?
    let art:String?
    let artStatus:String?
    let artOrigin:String?
    let artPathClass:String?
    struct Reply:Decodable{let id:String;let ok:Bool}
    let reply:Reply?
    private static let artworkCodes:Set<String> = ["ready-page","metadata-cdn","player-cdn","local-unavailable","unsupported-source","no-current-cover","ready-cdn","cdn-unavailable","decode-failed","cover-too-large","frame-limit"]
    private static let artworkPathClasses:Set<String> = ["local-data","local-blob","unsupported-scheme","music-cdn","music-cdn-unrecognized","yandex-image-proxy","music-other","other-path","unparseable"]
    static func selfTest(){
        let old=Data("{\"type\":\"state\",\"title\":\"fixture\",\"artist\":\"fixture\",\"playing\":true,\"canToggle\":true}".utf8)
        let current=Data("{\"type\":\"state\",\"protocolVersion\":1,\"title\":\"fixture\",\"artist\":\"fixture\",\"playing\":false,\"canToggle\":true,\"canSeek\":true,\"duration\":90,\"position\":30,\"session\":\"fixture\"}".utf8)
        let future=Data("{\"type\":\"state\",\"protocolVersion\":2,\"title\":\"fixture\",\"artist\":\"fixture\",\"playing\":true,\"canToggle\":true}".utf8)
        precondition(parse(old)?.title=="fixture")
        precondition(parse(current)?.canSeek==true)
        precondition(parse(future)==nil)
        print("PASS Chrome legacy and version-1 protocol compatibility; unknown future version rejected")
    }
    static func parse(_ data:Data)->ChromeSnapshot? {
        guard data.count<=4096,let v=try? JSONDecoder().decode(Self.self,from:data),
              v.type=="state",(v.protocolVersion==nil || v.protocolVersion==1),v.title.count<=250,v.artist.count<=250,
              v.position.map({$0.isFinite&&$0>=0}) ?? true,
              v.duration.map({$0.isFinite&&$0>=0}) ?? true,
              v.session.map({$0.utf8.count<=64}) ?? true,
              v.art.map({$0.utf8.count<=2800}) ?? true,
              v.artStatus.map({artworkCodes.contains($0)}) ?? true,
              v.artOrigin.map({$0.range(of:"^[a-z0-9.-]{1,100}$",options:.regularExpression) != nil}) ?? true,
              v.artPathClass.map({artworkPathClasses.contains($0)}) ?? true,
              v.reply.map({$0.id.count<=64}) ?? true else{return nil};return v
    }
}
private final class ChromeConnection {
    let fd:Int32
    private let guardLock=NSLock()
    private var stopped=false
    init(_ fd:Int32){self.fd=fd}
    func stop(){guardLock.lock();defer{guardLock.unlock()};if !stopped{stopped=true;shutdown(fd,SHUT_RDWR)}}
    func send(_ data:Data)->Bool {guardLock.lock();let active = !stopped;guardLock.unlock();return active && ChromeFrame.write(fd,data)}
    deinit{close(fd)}
}
final class ChromeMediaRemote:ObservableObject{
    @Published private(set) var status:MusicStatus?
    @Published private(set) var message="Открой Яндекс Музыку"
    @Published private(set) var pending=false
    @Published private(set) var supported=Set<MusicAction>()
    private(set) var session:String?
    @Published private(set) var seekable=false
    private(set) var artworkStatus="no-track"
    private(set) var artworkOrigin:String?
    private(set) var artworkPathClass:String?
    private var listener:DispatchSourceRead?
    private let acceptQueue=DispatchQueue(label:"IslandFlow.chrome.accept",qos:.utility)
    private var generation=0
    private var visible=false,suspended=false
    private var connection:ChromeConnection?
    private var expiry:Timer?
    private var commandTimer:Timer?
    private var commandID:String?
    var online:Bool{status?.online==true}
    var listening: Bool { listener != nil }
    func canControl(_ action:MusicAction)->Bool {
        visible && !suspended && online && supported.contains(action) && !pending
    }
    func setVisible(_ value:Bool){guard visible != value else{return};visible=value;update()}
    func setSuspended(_ value:Bool){guard suspended != value else{return};suspended=value;update()}
    private func update(){if visible && !suspended {start()}else{stop()}}
    private func show(_ value:MusicStatus?){if status != value{status=value}}
    private func msg(_ value:String){if message != value{message=value}}
    private func start(){
        guard listener==nil else{return}
        let fd=LocalChromeSocket.listener();guard fd>=0 else{msg("Не удалось открыть локальную связь");return}
        let flags=fcntl(fd,F_GETFL);guard flags>=0,fcntl(fd,F_SETFL,flags|O_NONBLOCK)==0 else{close(fd);unlink(socketPath);msg("Не удалось открыть локальную связь");return}
        generation += 1;let epoch=generation
        let source=DispatchSource.makeReadSource(fileDescriptor:fd,queue:acceptQueue)
        source.setEventHandler{[weak self] in
            while true {
                let client=accept(fd,nil,nil)
                if client<0{if errno==EINTR{continue};break}
                guard LocalChromeSocket.peerOK(client) else{close(client);continue}
                let f=fcntl(client,F_GETFL)
                if f>=0{_ = fcntl(client,F_SETFL,f & ~O_NONBLOCK)}
                var one:Int32=1;setsockopt(client,SOL_SOCKET,SO_NOSIGPIPE,&one,socklen_t(MemoryLayout<Int32>.size))
                var timeout=timeval(tv_sec:1,tv_usec:0);setsockopt(client,SOL_SOCKET,SO_SNDTIMEO,&timeout,socklen_t(MemoryLayout<timeval>.size))
                let c=ChromeConnection(client)
                DispatchQueue.main.async{[weak self] in
                    guard let self,self.generation==epoch,self.listener != nil else{c.stop();return}
                    if let old=self.connection { old.stop(); self.clear() };self.connection=c
                    self.readConnection(c,epoch:epoch)
                }
            }
        }
        // Ownership belongs to this source until cancellation is delivered. A new
        // listener cannot reuse this descriptor while the old accept callback runs.
        source.setCancelHandler{close(fd)}
        listener=source;source.resume()
    }
    private func readConnection(_ c:ChromeConnection,epoch:Int){
        DispatchQueue.global(qos:.utility).async{[weak self] in
            if c.send(Data("{\"type\":\"ready\",\"protocolVersion\":1}".utf8)){
                while let data=ChromeFrame.read(c.fd),let v=ChromeSnapshot.parse(data){
                    DispatchQueue.main.async{[weak self] in guard let self,self.generation==epoch,self.connection===c else{return};self.receive(v)}
                }
            }
            DispatchQueue.main.async{[weak self] in guard let self,self.generation==epoch,self.connection===c else{return};self.connection=nil;self.clear()}
        }
    }
    func stop(){
        generation += 1;connection?.stop();connection=nil
        if let source=listener{listener=nil;source.cancel();unlink(socketPath)}
        clear()
    }
    private func clear(){
        expiry?.invalidate();expiry=nil;commandTimer?.invalidate();commandTimer=nil;commandID=nil
        session=nil;artworkStatus="no-track";artworkOrigin=nil;artworkPathClass=nil;if seekable{seekable=false};show(nil);if pending{pending=false};if !supported.isEmpty{supported=[]};msg("Открой Яндекс Музыку")
    }
    private func receive(_ v:ChromeSnapshot){
        guard !v.title.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty else{clear();return}
        if session != v.session {
            session=v.session
            if pending && v.reply?.id != commandID {
                commandTimer?.invalidate();commandTimer=nil;commandID=nil;pending=false
            }
        }
        let permitsSeek=v.session != nil && v.canSeek==true && (v.duration ?? 0)>0 && v.position != nil
        if permitsSeek != seekable {seekable=permitsSeek}
        var allowed=Set<MusicAction>()
        if v.canToggle { allowed.insert(.toggle) }
        if v.session != nil && v.canNext == true { allowed.insert(.next) }
        if v.session != nil && v.canPrevious == true { allowed.insert(.previous) }
        if allowed != supported {supported=allowed}
        let image=v.art.flatMap { Data(base64Encoded:$0) }
        artworkStatus=v.artStatus ?? (image != nil ? "ready-page" : "no-diagnostic")
        artworkOrigin=v.artOrigin;artworkPathClass=v.artPathClass
        let track=MusicTrack(title:v.title,artist:v.artist,artwork:image)
        let state=MusicState(track:track,playing:v.playing,progress:v.position,duration:v.duration,volume:nil)
        show(MusicStatus(online:true,state:state,result:nil))
        if let result=v.reply,result.id==commandID{commandTimer?.invalidate();commandTimer=nil;commandID=nil;pending=false;msg(result.ok ? "Chrome" : "Нет подтверждения")}
        else if !pending{msg(v.canToggle ? "Chrome" : "Только информация")}
        expiry?.invalidate()
        let t=Timer(timeInterval:13,repeats:false){[weak self] _ in self?.clear()};t.tolerance=1;expiry=t;RunLoop.main.add(t,forMode:.common)
    }
    func send(_ action:MusicAction){
        guard canControl(action) else{return}
        sendCommand(action.rawValue,position:nil)
    }
    func seek(_ seconds:Double){
        guard seekable,visible,!suspended,online,!pending,seconds.isFinite,seconds>=0,
              let duration=status?.state?.duration,seconds<duration else{return}
        sendCommand("seek",position:seconds)
    }
    private func sendCommand(_ verb:String,position:Double?){
        guard let c=connection else{return}
        let id=UUID().uuidString;commandID=id;pending=true;msg("Выполняется…")
        var request:[String:Any]=["action":verb,"id":id];request["session"]=session;request["position"]=position
        guard let data=try? JSONSerialization.data(withJSONObject:request) else{clear();return}
        DispatchQueue.global(qos:.utility).async{[weak self] in if !c.send(data){DispatchQueue.main.async{[weak self] in guard self?.commandID==id else{return};self?.clear()}}}
        let t=Timer(timeInterval:4,repeats:false){[weak self] _ in guard let self,self.commandID==id else{return};self.pending=false;self.commandID=nil;self.msg("Нет подтверждения")};commandTimer=t;RunLoop.main.add(t,forMode:.common)
    }
    deinit{stop()}
}
