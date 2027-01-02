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
        let initParams:[String:Any]=["clientInfo":["name":"codex_live","title":"Codex Live","version":"0.1.0"]]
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
