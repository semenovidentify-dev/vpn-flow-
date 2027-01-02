import AppKit
import Darwin
import Foundation
import CoreFoundation

// The installed Codex CLI owns authentication and its service protocol.
// Only the documented app-server read is sent; no threads, prompts, token
// files, private session history, reset/purchase commands or raw JSON logs.
struct CodexWindowQuota:Equatable {
    let used:Int
    let minutes:Int?
    let reset:Date?
    var remaining:Int{100-used}
    var windowName:String {
        guard let n=minutes,n>0 else{return "Лимит"}
        if n%1440==0{return "\(n/1440) дн."}
        if n%60==0{return "\(n/60) ч."}
        return "\(n) мин."
    }
}
struct CodexQuotaSnapshot:Equatable {
    let windows:[CodexWindowQuota]
    let ordinaryUsageAllowed:Bool?
}
enum CodexQuotaResult {
    case available(CodexQuotaSnapshot)
    case unavailable(String)
}
enum CodexQuotaReader {
    private static let queue=DispatchQueue(label:"IslandFlow.codex.read",qos:.utility)
    static func parse(_ result:[String:Any])->CodexQuotaSnapshot? {
        let map=result["rateLimitsByLimitId"] as? [String:Any]
        let explicit=map?["codex"] as? [String:Any]
        let legacy=result["rateLimits"] as? [String:Any]
        guard let bucket=explicit ?? ((legacy?["limitId"] as? String)=="codex" ? legacy:nil) else{return nil}
        if let id=bucket["limitId"] as? String,id != "codex"{return nil}
        let windows=["primary","secondary"].compactMap{key -> CodexWindowQuota? in
            guard let item=bucket[key] as? [String:Any],let number=item["usedPercent"] as? NSNumber,CFGetTypeID(number) != CFBooleanGetTypeID(),
                  let used=item["usedPercent"] as? Int,(0...100).contains(used) else{return nil}
            let minutes=(item["windowDurationMins"] as? Int).flatMap{(1...525600).contains($0) ? $0:nil}
            let reset=(item["resetsAt"] as? Int).flatMap{(1_500_000_000...4_200_000_000).contains($0) ? Date(timeIntervalSince1970:Double($0)):nil}
            return CodexWindowQuota(used:used,minutes:minutes,reset:reset)
        }
        guard !windows.isEmpty else{return nil}
        return CodexQuotaSnapshot(windows:windows,ordinaryUsageAllowed:result["ordinaryUsageAllowed"] as? Bool)
    }
    private static func executable()->URL? {
        let home=FileManager.default.homeDirectoryForCurrentUser
        let paths=[URL(fileURLWithPath:"/Applications/Codex.app/Contents/Resources/codex"),
                   URL(fileURLWithPath:"/Applications/Codex.app/Contents/Resources/bin/codex"),
                   URL(fileURLWithPath:"/opt/homebrew/bin/codex"),
                   URL(fileURLWithPath:"/usr/local/bin/codex"),
                   home.appendingPathComponent(".local/bin/codex")]
        return paths.first{FileManager.default.isExecutableFile(atPath:$0.path)}
    }
    static func read(_ completion:@escaping(CodexQuotaResult)->Void){
        queue.async{
            let result=execute()
            DispatchQueue.main.async{completion(result)}
        }
    }
    private static func execute(fixture:URL?=nil)->CodexQuotaResult {
        guard let exe=fixture ?? executable() else{return .unavailable("Codex CLI не найден на этом Mac. Лимит неизвестен.")}
        let process=Process(),input=Pipe(),output=Pipe()
        process.executableURL=exe;process.arguments=["app-server","--listen","stdio://"]
        process.currentDirectoryURL=FileManager.default.temporaryDirectory
        process.standardInput=input;process.standardOutput=output;process.standardError=FileHandle.nullDevice
        // GUI applications have a minimal PATH; limit it to standard install
        // locations so the official npm launcher can locate its interpreter.
        var environment=ProcessInfo.processInfo.environment
        environment["PATH"]="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
        environment.removeValue(forKey:"CODEX_API_KEY");environment.removeValue(forKey:"OPENAI_API_KEY")
        process.environment=environment
        do{try process.run()}catch{return .unavailable("Codex CLI не запустился.")}
        defer{
            try? input.fileHandleForWriting.close()
            try? output.fileHandleForReading.close()
            if process.isRunning {process.terminate()}
        }
        func send(_ object:[String:Any])->Bool {
            guard process.isRunning,let encoded=try? JSONSerialization.data(withJSONObject:object) else{return false}
            do {var data=encoded;data.append(10);try input.fileHandleForWriting.write(contentsOf:data);return true}
            catch{return false}
        }
        let initParams:[String:Any]=["clientInfo":["name":"island_flow","title":"Island Flow","version":"0.4.4"]]
        guard send(["id":1,"method":"initialize","params":initParams]) else{return .unavailable("Не удалось подключиться к Codex CLI.")}
        let until=ProcessInfo.processInfo.systemUptime+12
        let fd=output.fileHandleForReading.fileDescriptor
        var accumulated=Data(),buffer=[UInt8](repeating:0,count:8192),requested=false
        while ProcessInfo.processInfo.systemUptime<until {
            var pfd=pollfd(fd:fd,events:Int16(POLLIN),revents:0)
            let ready=Darwin.poll(&pfd,1,100)
            if ready<0 {if errno==EINTR {continue};break}
            if ready==0 {if !process.isRunning{break};continue}
            let n=buffer.withUnsafeMutableBytes{Darwin.read(fd,$0.baseAddress,$0.count)}
            if n<=0{break}
            accumulated.append(contentsOf:buffer.prefix(n))
            guard accumulated.count<=524288 else{break}
            while let boundary=accumulated.firstIndex(of:10) {
                let row=Data(accumulated[..<boundary]);accumulated.removeSubrange(accumulated.startIndex...boundary)
                guard let object=(try? JSONSerialization.jsonObject(with:row)) as? [String:Any],let id=object["id"] as? Int else{continue}
                if id==1 && !requested {
                    guard object["error"]==nil,object["result"] != nil,
                          send(["method":"initialized"]),
                          send(["id":2,"method":"account/rateLimits/read","params":NSNull()]) else{return .unavailable("Версия Codex CLI не поддержала чтение лимитов.")}
                    requested=true
                } else if id==2 && requested {
                    // Ignore all account identifiers and other fields. Never
                    // claim that model credits or reset are known on error.
                    guard object["error"]==nil,let result=object["result"] as? [String:Any],let parsed=parse(result) else{return .unavailable("Codex не вернул доступный лимит авторизованного аккаунта.")}
                    return .available(parsed)
                }
            }
        }
        return .unavailable("Codex CLI не подтвердил данные за 12 секунд.")
    }
    static func hostedFixture(){
        guard ProcessInfo.processInfo.environment["GITHUB_ACTIONS"]=="true",ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted",
              let tmp=ProcessInfo.processInfo.environment["RUNNER_TEMP"] else{return}
        let exe=URL(fileURLWithPath:tmp).appendingPathComponent("island-codex-rpc-fixture")
        switch execute(fixture:exe) {
        case .available(let result):
            precondition(result.windows.count==2 && result.windows[0].remaining==70 && result.windows[1].remaining==40)
            print("PASS exact stdio initialize/read sequence, two validated Codex windows, synthetic executable; no account or model accessed")
        case .unavailable:preconditionFailure("Codex read-only RPC integration fixture failed")
        }
    }
    static func selfTest(){
        let window:[String:Any]=["usedPercent":35,"windowDurationMins":300,"resetsAt":2_000_000_000]
        let bucket:[String:Any]=["limitId":"codex","primary":window]
        precondition(parse(["rateLimits":bucket])?.windows.first?.remaining==65)
        precondition(parse(["rateLimitsByLimitId":["codex":bucket]])?.windows.first?.minutes==300)
        precondition(parse(["rateLimits":["limitId":"other","primary":window]])==nil)
        precondition(parse(["rateLimits":["limitId":"codex","primary":["usedPercent":180]]])==nil)
        precondition(parse(["rateLimits":["limitId":"codex","primary":["usedPercent":true]]])==nil)
        print("PASS Codex official rate-limit response parser, unknown/other/invalid buckets rejected; no actual account queried in test")
    }
}
final class CodexQuotaInspector:NSWindowController,NSWindowDelegate {
    private let title=NSTextField(wrappingLabelWithString:"Остаток лимитов Codex")
    private let primary=NSTextField(wrappingLabelWithString:"")
    private let secondary=NSTextField(wrappingLabelWithString:"")
    private let status=NSTextField(wrappingLabelWithString:"")
    private let refresh=NSButton(title:"Обновить",target:nil,action:nil)
    private var epoch=UUID(),busy=false
    init(){
        let window=NSWindow(contentRect:NSRect(x:0,y:0,width:356,height:222),styleMask:[.titled,.closable],backing:.buffered,defer:false)
        window.title="Лимиты Codex";window.isReleasedWhenClosed=false
        super.init(window:window)
        window.delegate=self
        let stack=NSStackView();stack.orientation = .vertical;stack.alignment = .leading;stack.spacing=11
        stack.edgeInsets=NSEdgeInsets(top:17,left:19,bottom:15,right:19)
        title.font = .systemFont(ofSize:14,weight:.semibold)
        for label in [title,primary,secondary,status]{label.preferredMaxLayoutWidth=318}
        primary.font = .systemFont(ofSize:13);secondary.font = .systemFont(ofSize:13)
        status.font = .systemFont(ofSize:11);status.textColor = .secondaryLabelColor
        refresh.target=self;refresh.action=#selector(read);refresh.bezelStyle = .rounded
        [title,primary,secondary,status,refresh].forEach{stack.addArrangedSubview($0)}
        let container=NSView();container.addSubview(stack);stack.translatesAutoresizingMaskIntoConstraints=false
        NSLayoutConstraint.activate([stack.leadingAnchor.constraint(equalTo:container.leadingAnchor),stack.trailingAnchor.constraint(equalTo:container.trailingAnchor),stack.topAnchor.constraint(equalTo:container.topAnchor),stack.bottomAnchor.constraint(lessThanOrEqualTo:container.bottomAnchor)])
        window.contentView=container
    }
    required init?(coder:NSCoder){fatalError("init(coder:)")}
    func show(){
        guard let window else{return}
        if !window.isVisible {window.center()}
        NSApp.activate(ignoringOtherApps:true);window.makeKeyAndOrderFront(nil)
        if !busy{read()} else {primary.stringValue="Предыдущий запрос завершается…";refresh.isEnabled=false}
    }
    @objc private func read(){
        guard !busy else{return};busy=true;refresh.isEnabled=false;epoch=UUID();let id=epoch
        primary.stringValue="Запрашиваю Codex CLI…";secondary.stringValue="";status.stringValue=""
        CodexQuotaReader.read{[weak self] result in
            guard let self else{return}
            self.busy=false;self.refresh.isEnabled=true
            guard self.epoch==id,self.window?.isVisible==true else{return}
            switch result{
            case .available(let snapshot):
                func row(_ value:CodexWindowQuota)->String{
                    let when=value.reset.map{date -> String in
                        let f=DateFormatter();f.dateStyle = .short;f.timeStyle = .short
                        return (date>Date() ? "Сброс: ":"Указанный сброс прошёл: ")+f.string(from:date)
                    } ?? "Сброс неизвестен"
                    return value.windowName+" · осталось \(value.remaining)%\n"+when
                }
                self.primary.stringValue=row(snapshot.windows[0]);self.secondary.stringValue=snapshot.windows.count>1 ? row(snapshot.windows[1]):""
                self.status.stringValue=snapshot.ordinaryUsageAllowed==false ? "Сервис сейчас не разрешает обычное включённое использование.": "Снимок текущего CLI-аккаунта. Обновлено только по запросу."
            case .unavailable(let reason):self.primary.stringValue="Недоступно";self.secondary.stringValue="";self.status.stringValue=reason
            }
        }
    }
    func windowWillClose(_ notification:Notification){epoch=UUID();primary.stringValue="";secondary.stringValue="";status.stringValue=""}
}
