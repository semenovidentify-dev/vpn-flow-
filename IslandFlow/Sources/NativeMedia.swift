import AppKit
import Combine
import Carbon
import Foundation

enum MediaSource: String, CaseIterable {
    case appleMusic, spotify, musicFlow, chromeYandex
    var name: String { switch self { case .appleMusic: return "Apple Music"; case .spotify: return "Spotify"; case .musicFlow: return "Music Flow"; case .chromeYandex: return "Яндекс Музыка · Chrome" } }
    var bundleID: String? { switch self { case .appleMusic: return "com.apple.Music"; case .spotify: return "com.spotify.client"; case .musicFlow, .chromeYandex: return nil } }
}
enum NativeRead {
    case state(MusicStatus), unavailable(String), consentRequired, denied
}
protocol NativeMediaAccess: AnyObject {
    func running(_ source: MediaSource) -> Bool
    func read(_ source: MediaSource, ask: Bool, action: MusicAction?, completion: @escaping (NativeRead) -> Void)
}
final class AppleEventMediaAccess: NativeMediaAccess {
    private let queue = DispatchQueue(label: "IslandFlow.media.appleevents", qos: .utility)
    private var scripts: [String: NSAppleScript] = [:]
    private var coverKey:String?
    private var coverBytes:Data?
    private func localCover(id:String, title:String, artist:String)->Data? {
        let key = title + "\u{0}" + artist
        if key == coverKey {return coverBytes}
        coverKey = key; coverBytes = nil
        // Fixed script only. Validate identity again in case the song changed.
        let body = """
        if application id "com.apple.Music" is not running then return {}
        with timeout of 2 seconds
            tell application id "com.apple.Music"
                try
                    set t to current track
                    return {name of t, artist of t, raw data of artwork 1 of t}
                on error
                    return {}
                end try
            end tell
        end timeout
        """
        guard id=="com.apple.Music", running(.appleMusic),
              let script=scripts["cover"] ?? NSAppleScript(source:body) else{return nil}
        scripts["cover"]=script
        var error:NSDictionary?
        let v=script.executeAndReturnError(&error)
        guard error==nil, v.numberOfItems==3, v.atIndex(1)?.stringValue==title,
              v.atIndex(2)?.stringValue==artist, let bytes=v.atIndex(3)?.data, bytes.count<=4_194_304 else{return nil}
        coverBytes=bytes
        return bytes
    }
    func running(_ source: MediaSource) -> Bool {
        guard let id = source.bundleID else {return false}
        return !NSRunningApplication.runningApplications(withBundleIdentifier: id).isEmpty
    }
    static func script(_ source: MediaSource, action: MusicAction?) -> String? {
        guard let id=source.bundleID else{return nil}
        let command: String
        switch action {case .toggle: command="playpause";case .next: command="next track";case .previous: command="previous track";case nil: command=""}
        let scale = source == .spotify ? " / 1000.0" : ""
        return """
        if application id "\(id)" is not running then return {}
        with timeout of 2 seconds
            tell application id "\(id)"
                \(command)
                set isPlaying to player state is playing
                try
                    set t to current track
                    set trackTitle to name of t
                    set trackArtist to artist of t
                    set trackDuration to (duration of t as real)\(scale)
                    set trackPosition to player position as real
                    return {isPlaying, trackTitle, trackArtist, trackPosition, trackDuration}
                on error
                    return {isPlaying, "", "", 0, 0}
                end try
            end tell
        end timeout
        """
    }
    func read(_ source: MediaSource, ask: Bool, action: MusicAction?, completion: @escaping (NativeRead) -> Void) {
        queue.async { [weak self] in
            guard let self else{return}
            let result=self.execute(source, ask:ask, action:action)
            DispatchQueue.main.async { completion(result) }
        }
    }
    // Send user-visible metadata as Apple event descriptors, never as script source.
    func seek(_ source:MediaSource,track:MusicTrack,position:Double,completion:@escaping (Bool)->Void) {
        queue.async { [weak self] in
            let ok=self?.performSeek(source,track:track,position:position) ?? false
            DispatchQueue.main.async{completion(ok)}
        }
    }
    private func performSeek(_ source:MediaSource,track:MusicTrack,position:Double)->Bool {
        guard let id=source.bundleID, running(source),let title=track.title,
              position.isFinite,position>=0,position<360000 else{return false}
        let target=NSAppleEventDescriptor(bundleIdentifier:id)
        guard AEDeterminePermissionToAutomateTarget(target.aeDesc,AEEventClass(typeWildCard),AEEventID(typeWildCard),false)==noErr else{return false}
        let body="""
        on moveplayback(wantTitle, wantArtist, newPos)
          if application id "\(id)" is not running then return false
          with timeout of 2 seconds
            tell application id "\(id)"
              set t to current track
              if (name of t as text) is not wantTitle then return false
              if (artist of t as text) is not wantArtist then return false
              set player position to newPos
              return true
            end tell
          end timeout
        end moveplayback
        """
        let key=source.rawValue+"seek"
        guard let script=scripts[key] ?? NSAppleScript(source:body) else{return false}
        scripts[key]=script
        let event=NSAppleEventDescriptor(eventClass:AEEventClass(kASAppleScriptSuite),eventID:AEEventID(kASSubroutineEvent),targetDescriptor:nil,returnID:AEReturnID(kAutoGenerateReturnID),transactionID:AETransactionID(kAnyTransactionID))
        event.setParam(NSAppleEventDescriptor(string:"moveplayback"),forKeyword:AEKeyword(keyASSubroutineName))
        let args=NSAppleEventDescriptor.list()
        args.insert(NSAppleEventDescriptor(string:title),at:1)
        args.insert(NSAppleEventDescriptor(string:track.artist ?? ""),at:2)
        args.insert(NSAppleEventDescriptor(double:position),at:3)
        event.setParam(args,forKeyword:AEKeyword(keyDirectObject))
        var error:NSDictionary?
        let result=script.executeAppleEvent(event,error:&error)
        return error==nil && result.booleanValue
    }
    private func execute(_ source: MediaSource, ask: Bool, action: MusicAction?) -> NativeRead {
        guard let id=source.bundleID, running(source), let body=Self.script(source,action:action) else {return .unavailable("Открой плеер")}
        let target=NSAppleEventDescriptor(bundleIdentifier:id)
        let permission=AEDeterminePermissionToAutomateTarget(target.aeDesc, AEEventClass(typeWildCard), AEEventID(typeWildCard), ask)
        if permission == -1744 {return .consentRequired}
        if permission == -1743 {return .denied}
        guard permission == noErr else{return .unavailable("Плеер недоступен")}
        guard running(source) else{return .unavailable("Открой плеер")}
        let key = source.rawValue + (action?.rawValue ?? "status")
        guard let script=scripts[key] ?? NSAppleScript(source:body) else{return .unavailable("Плеер не поддержан")}
        scripts[key]=script
        var error: NSDictionary?
        let value=script.executeAndReturnError(&error)
        guard error == nil, value.numberOfItems==5 else {
            if let n=error?["NSAppleScriptErrorNumber"] as? Int, n == -1743{return .denied}
            return .unavailable("Нет ответа от плеера")
        }
        let title=value.atIndex(2)?.stringValue?.trimmingCharacters(in:.whitespacesAndNewlines) ?? ""
        let artist=value.atIndex(3)?.stringValue?.trimmingCharacters(in:.whitespacesAndNewlines) ?? ""
        var track=title.isEmpty ? nil : MusicTrack(title:String(title.prefix(250)),artist:String(artist.prefix(250)))
        if source == .appleMusic, track != nil {
            track?.artwork=localCover(id:id,title:title,artist:artist)
        } else {coverKey=nil;coverBytes=nil}
        let state=MusicState(track:track,playing:value.atIndex(1)?.booleanValue,progress:value.atIndex(4)?.doubleValue,duration:value.atIndex(5)?.doubleValue,volume:nil)
        return .state(MusicStatus(online:true,state:state,result:nil))
    }
}
final class NativeMediaRemote: ObservableObject {
    @Published private(set) var status: MusicStatus?
    @Published private(set) var pending=false
    @Published private(set) var message="Открой плеер"
    private let access: NativeMediaAccess
    private var source:MediaSource = .appleMusic
    private var visible=false, suspended=false, expanded=false, busy=false, blocked=false
    private var generation=0
    private var deferredAsk=false
    private var queuedAction:MusicAction?
    private var queuedSeek:(MusicTrack,Double)?
    private var timer:Timer?
    private var observers:[NSObjectProtocol]=[]
    init(access: NativeMediaAccess = AppleEventMediaAccess(), observe:Bool=true) {
        self.access=access
        if observe {
            let nc=NSWorkspace.shared.notificationCenter
            for name in [NSWorkspace.didLaunchApplicationNotification,NSWorkspace.didTerminateApplicationNotification] {
                observers.append(nc.addObserver(forName:name,object:nil,queue:.main) { [weak self] note in
                    guard let self,let app=note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication,
                          app.bundleIdentifier==self.source.bundleID else{return}
                    self.blocked=false;self.invalidate();self.refresh()
                })
            }
        }
    }
    var online:Bool {status?.online==true}
    var canControl:Bool {visible && !suspended && online && !pending && status?.state?.track != nil}
    private func publish(_ value:MusicStatus?) {if status != value {status=value}}
    private func msg(_ value:String){if message != value{message=value}}
    private func invalidate(){generation += 1;timer?.invalidate();timer=nil;deferredAsk=false;queuedAction=nil;queuedSeek=nil;publish(nil);pending=false}
    func select(_ value:MediaSource, ask:Bool=false) {
        source=value;blocked=false;invalidate()
        refresh(ask:ask)
    }
    func setVisible(_ value:Bool, ask:Bool=false) {guard visible != value else{if value && ask {authorize()};return};visible=value;invalidate();if value {refresh(ask:ask)}}
    func setSuspended(_ value:Bool){guard suspended != value else{return};suspended=value;invalidate();if !value{refresh()}}
    func setExpanded(_ value:Bool){guard expanded != value else{return};expanded=value;timer?.invalidate();timer=nil;schedule()}
    func authorize(){blocked=false;invalidate();refresh(ask:true)}
    func send(_ action:MusicAction){guard canControl else{return};if busy {queuedAction=action;pending=true;msg("Выполняется…")} else {refresh(action:action)}}
    func seek(_ position:Double){
        guard canControl, let concrete=access as? AppleEventMediaAccess,let track=status?.state?.track else{return}
        if busy {queuedSeek=(track,position);pending=true;return}
        let epoch=generation
        timer?.invalidate();timer=nil;busy=true;pending=true
        concrete.seek(source,track:track,position:position){[weak self] ok in
            guard let self else{return}
            self.busy=false
            if self.generation==epoch {self.pending=false;if !ok{self.msg("Нет подтверждения")}}
            self.refresh(ask:self.deferredAsk)
        }
    }
    private func refresh(ask:Bool=false, action:MusicAction?=nil) {
        guard visible && !suspended && !blocked && source.bundleID != nil else{return}
        if busy {if ask {deferredAsk=true};return}
        deferredAsk=false
        timer?.invalidate();timer=nil
        guard access.running(source) else {publish(nil);msg("Открой плеер");return}
        let epoch=generation
        busy=true
        if action != nil {pending=true;msg("Выполняется…")}
        access.read(source,ask:ask,action:action) { [weak self] result in
            guard let self else{return}
            self.busy=false
            guard self.generation==epoch else { let ask=self.deferredAsk;self.refresh(ask:ask);return }
            self.pending=false
            switch result {
            case .state(let value): self.publish(value);self.msg(value.state?.track == nil ? "Ожидает трек" : self.source.name)
            case .consentRequired:self.publish(nil);self.blocked=true;self.msg("Разреши управление")
            case .denied:self.publish(nil);self.blocked=true;self.msg("Нет разрешения")
            case .unavailable(let reason):self.publish(nil);self.msg(reason)
            }
            if let (expected,pos)=self.queuedSeek {
                self.queuedSeek=nil
                if self.canControl && self.status?.state?.track==expected {self.seek(pos);return}
            }
            if let queued=self.queuedAction {self.queuedAction=nil;if self.online && !self.blocked {self.refresh(action:queued);return}}
            self.schedule()
        }
    }
    private func schedule() {
        guard visible && !suspended && !blocked && !busy && timer==nil && source.bundleID != nil && access.running(source) else{return}
        let seconds:Double = status?.state?.track == nil ? 8 : (expanded && status?.state?.playing == true ? 2 : 3)
        let t=Timer(timeInterval:seconds,repeats:false){[weak self] _ in self?.timer=nil;self?.refresh()}
        t.tolerance=seconds*0.1;timer=t;RunLoop.main.add(t,forMode:.common)
    }
    deinit{timer?.invalidate();for o in observers {NSWorkspace.shared.notificationCenter.removeObserver(o)}}
}

// A single explicit source at a time. No default networking or background access to other apps.
final class MediaHub: ObservableObject {
    @Published private(set) var status:MusicStatus?
    @Published private(set) var source:MediaSource
    @Published private(set) var message="Открой плеер"
    @Published private(set) var pending=false
    private let native:NativeMediaRemote
    private let flow:MusicRemote
    private let chrome:ChromeMediaRemote
    private let defaults:UserDefaults
    private var visible=false,suspended=false,expanded=false
    private var cancellables=Set<AnyCancellable>()
    private static let key="IslandFlow.mediaSource"
    init(defaults:UserDefaults = .standard, native:NativeMediaRemote=NativeMediaRemote(), flow:MusicRemote=MusicRemote(), chrome:ChromeMediaRemote=ChromeMediaRemote()){
        self.defaults=defaults;self.native=native;self.flow=flow;self.chrome=chrome
        source=MediaSource(rawValue:defaults.string(forKey:Self.key) ?? "") ?? .appleMusic
        native.$status.sink{[weak self] value in guard let self,self.source.bundleID != nil else{return};self.setStatus(value)}.store(in:&cancellables)
        native.$message.sink{[weak self] value in guard let self,self.source.bundleID != nil else{return};self.setMessage(value)}.store(in:&cancellables)
        native.$pending.sink{[weak self] value in guard let self,self.source.bundleID != nil else{return};self.pending=value}.store(in:&cancellables)
        flow.$status.sink{[weak self] value in guard let self,self.source == .musicFlow else{return};self.setStatus(value)}.store(in:&cancellables)
        flow.$message.sink{[weak self] value in guard let self,self.source == .musicFlow else{return};self.setMessage(value)}.store(in:&cancellables)
        flow.$pending.sink{[weak self] value in guard let self,self.source == .musicFlow else{return};self.pending=value}.store(in:&cancellables)
        chrome.$status.sink{[weak self] value in guard let self,self.source == .chromeYandex else{return};self.setStatus(value)}.store(in:&cancellables)
        chrome.$message.sink{[weak self] value in guard let self,self.source == .chromeYandex else{return};self.setMessage(value)}.store(in:&cancellables)
        chrome.$pending.sink{[weak self] value in guard let self,self.source == .chromeYandex else{return};self.pending=value}.store(in:&cancellables)
        chrome.$seekable.sink{[weak self] _ in guard let self,self.source == .chromeYandex else{return};self.objectWillChange.send()}.store(in:&cancellables)
        chrome.$supported.sink{[weak self] _ in guard let self,self.source == .chromeYandex else{return};self.objectWillChange.send()}.store(in:&cancellables)
    }
    private(set) var artwork:NSImage?
    private(set) var sampledAt=Date()
    private func setStatus(_ value:MusicStatus?){
        guard status != value else{return}
        if status?.state?.track?.artwork != value?.state?.track?.artwork {
            artwork=value?.state?.track?.artwork.flatMap(CoverArt.image)
        }
        sampledAt=Date()
        status=value
    }
    var playbackID:String {
        [source.rawValue,source == .chromeYandex ? chrome.session ?? "" : "",trackTitle ?? "",artist ?? ""].joined(separator:"\u{0}")
    }
    var canSeek:Bool {
        guard online,let duration=status?.state?.duration,duration>0,duration.isFinite,
              duration<360000,status?.state?.progress != nil else{return false}
        return source == .chromeYandex ? chrome.seekable : source.bundleID != nil
    }
    func seek(_ value:Double,for id:String) {
        guard id==playbackID,canSeek,visible,!suspended,!pending,value.isFinite,
              let duration=status?.state?.duration else{return}
        let seconds=min(max(0,duration-0.15),max(0,value))
        if source == .chromeYandex {chrome.seek(seconds)} else {native.seek(seconds)}
    }
    func supports(_ action:MusicAction)->Bool {
        source != .chromeYandex || chrome.supported.contains(action)
    }
    private func setMessage(_ value:String){if message != value{message=value}}
    var selectedPort:Int {flow.selectedPort}
    var online:Bool {status?.online==true}
    var coverDiagnostic:String {
        let summary=coverDiagnosticMessage
        guard source == .chromeYandex,artwork==nil,let kind=chrome.artworkPathClass else{return summary}
        return summary+"\nИсточник: "+(chrome.artworkOrigin ?? "локальный")+" · тип пути: "+kind
    }
    private var coverDiagnosticMessage:String {
        if artwork != nil {return "Обложка загружена и декодирована из текущего плеера."}
        if source != .chromeYandex {return "Текущий источник не передал доступную обложку."}
        if status?.state?.track?.artwork != nil {return "Изображение передано, но не распознано как допустимая обложка."}
        switch chrome.artworkStatus {
        case "no-track":return "Нет текущего трека в Яндекс Музыке."
        case "no-current-cover":return "Плеер не передал ссылку на обложку, а однозначно связать изображение с текущим треком не удалось."
        case "unsupported-source":return "Источник обложки не входит в разрешённую область. Чужие адреса не запрашиваются."
        case "local-unavailable":return "Локальное изображение из MediaSession пока недоступно."
        case "metadata-cdn","player-cdn":return "Найден адрес обложки текущего трека. Ожидается ответ CDN Яндекса."
        case "cdn-unavailable":return "CDN Яндекса не вернул доступное изображение. Проверь разрешения установленного расширения на CDN. Обновление вкладки требуется только после новой установки расширения."
        case "decode-failed":return "CDN вернул файл, но браузер не смог декодировать изображение."
        case "cover-too-large","frame-limit":return "Изображение не прошло ограничение размера локального сообщения."
        case "ready-page","ready-cdn":return "Источник сообщал о готовой обложке, но изображения нет в текущем состоянии."
        default:return "Нет диагностических данных. Дождись автоматического подключения или нажми значок расширения в уже открытой вкладке."
        }
    }
    var trackTitle:String? {online ? status?.state?.track?.title:nil}
    var artist:String? {online ? status?.state?.track?.artist:nil}
    var playing:Bool {online && status?.state?.playing==true}
    func canControl(_ action:MusicAction)->Bool {switch source {case .chromeYandex:return chrome.canControl(action);case .musicFlow:return flow.canControl;default:return native.canControl}}
    var progressFraction:Double? {guard online,let p=status?.state?.progress,let d=status?.state?.duration,p.isFinite,d.isFinite,d>0 else{return nil};return min(1,max(0,p/d))}
    func restore() {if source == .musicFlow{flow.restore()}else if source == .chromeYandex{do{try ChromeSetup.repairIfOwned();setMessage(chrome.message)}catch{setMessage("Не удалось восстановить связь Chrome")}}else{native.select(source)}}
    func select(_ value:MediaSource, ask:Bool=false){
        native.setVisible(false);flow.setVisible(false);chrome.setVisible(false)
        source=value;defaults.set(value.rawValue,forKey:Self.key);setStatus(nil);pending=false
        if value == .musicFlow {flow.restore();setMessage(flow.message);flow.setVisible(visible)}
        else if value == .chromeYandex {setMessage(chrome.message);chrome.setVisible(visible)}
        else {native.select(value);setMessage(native.message);native.setVisible(visible,ask:ask)}
    }
    var isHidden:Bool { !visible }
    func setVisible(_ value:Bool,ask:Bool=false){visible=value;if source == .musicFlow{flow.setVisible(value)}else if source == .chromeYandex{chrome.setVisible(value)}else{native.setVisible(value,ask:ask)}}
    func setExpanded(_ value:Bool){expanded=value;native.setExpanded(value);flow.setExpanded(value)}
    func setSuspended(_ value:Bool){suspended=value;native.setSuspended(value);flow.setSuspended(value);chrome.setSuspended(value)}
    func send(_ action:MusicAction){if source == .musicFlow{flow.send(action)}else if source == .chromeYandex{chrome.send(action)}else{native.send(action)}}
    func configure(port:Int,token:String)->Bool {guard flow.configure(port:port,token:token) else{return false};native.setVisible(false);chrome.setVisible(false);source = .musicFlow;defaults.set(source.rawValue,forKey:Self.key);setStatus(flow.status);setMessage(flow.message);pending=flow.pending;flow.setVisible(visible);return true}
    func disconnect()->Bool {guard flow.disconnect() else{return false};if source == .musicFlow{select(.appleMusic)};return true}
}
