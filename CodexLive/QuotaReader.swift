import AppKit
import Darwin
import Foundation
import CoreFoundation
import Security
import UniformTypeIdentifiers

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
    private static let queue=DispatchQueue(label:"CodexLive.codex.read",qos:.utility)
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
    private static let officialBundleID = "com.openai.codex"
    private static let bundledPaths = ["Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex",
                                        "Contents/Resources/codex-cli/bin/codex",
                                        "Contents/Resources/codex",
                                        "Contents/Resources/bin/codex"]
    struct Source {
        let url: URL
        let label: String
    }
    private static func officialSignature(_ url: URL) -> Bool {
        var code: SecStaticCode?, requirement: SecRequirement?
        let flags = SecCSFlags(rawValue: 0)
        guard SecStaticCodeCreateWithPath(url as CFURL, flags, &code) == errSecSuccess,
              let code,
              SecRequirementCreateWithString("anchor apple generic and certificate leaf[subject.OU] = \"2DC432GLL2\"" as CFString, flags, &requirement) == errSecSuccess,
              let requirement else { return false }
        return SecStaticCodeCheckValidity(code, flags, requirement) == errSecSuccess
    }
    private static func bundledSource(_ app: URL) -> Source? {
        guard Bundle(url: app)?.bundleIdentifier == officialBundleID,
              officialSignature(app) else { return nil }
        for path in bundledPaths {
            let url = app.appendingPathComponent(path)
            // App seal plus exact path; only a verified first-party app.
            guard FileManager.default.isExecutableFile(atPath: url.path) else { continue }
            let real = url.resolvingSymlinksInPath()
            guard real.path.hasPrefix(app.resolvingSymlinksInPath().path + "/"),
                  real.lastPathComponent == "codex" else { continue }
            return Source(url: url, label: app.deletingPathExtension().lastPathComponent + " · встроенный Codex CLI")
        }
        return nil
    }
    static func discover() -> Source? {
        let home = FileManager.default.homeDirectoryForCurrentUser
        let standard = [
            URL(fileURLWithPath:"/Applications/ChatGPT.app"),
            URL(fileURLWithPath:"/Applications/Codex.app"),
            home.appendingPathComponent("Applications/ChatGPT.app"),
            home.appendingPathComponent("Applications/Codex.app")]
        let registered = NSWorkspace.shared.urlForApplication(withBundleIdentifier: officialBundleID)
        let apps = (registered.map { [$0] } ?? []) + standard
        for app in apps { if let source = bundledSource(app) { return source } }
        let paths=[URL(fileURLWithPath:"/opt/homebrew/bin/codex"),
                   URL(fileURLWithPath:"/usr/local/bin/codex"),
                   home.appendingPathComponent(".local/bin/codex"),
                   home.appendingPathComponent(".codex/bin/codex")]
        return paths.first { FileManager.default.isExecutableFile(atPath:$0.path) }.map {
            Source(url: $0, label: "Установленный Codex CLI")
        }
    }
    static func validateSelected(_ url: URL) -> Source? {
        if url.pathExtension.lowercased() == "app" { return bundledSource(url) }
        guard url.lastPathComponent == "codex",
              FileManager.default.isExecutableFile(atPath: url.path) else { return nil }
        // Explicit user-selected CLI only. Never invoke arbitrary shell commands.
        return Source(url: url, label: "Выбранный Codex CLI")
    }
    static func read(source: Source?, _ completion:@escaping(CodexQuotaResult)->Void){
        queue.async{
            let result=execute(source: source)
            DispatchQueue.main.async{completion(result)}
        }
    }
    private static func execute(source: Source? = nil, fixture:URL?=nil)->CodexQuotaResult {
        guard let exe=fixture ?? source?.url else { return .unavailable("Codex CLI не найден. Выберите установленный ChatGPT/Codex в приложениях или официальный codex CLI.") }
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
        let initParams:[String:Any]=["clientInfo":["name":"codex_live","title":"Codex Live","version":"0.1.1"]]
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
