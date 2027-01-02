import AppKit
import Darwin
import Security

// Only these exact previous Island Center releases are approved for a
// graceful replacement. No forceTerminate, kill, or foreign process action.
struct InstancePolicy {
    static let id = "media.semenov.islandcenter"
    static let previousBuilds = ["1.3":"4","1.4":"5","1.5":"6","1.6":"7","1.7":"8","1.8":"9"]
    static func approved(version: String, build: String, name: String, executable: String,
                         bundleID: String, purpose: String) -> Bool {
        previousBuilds[version] == build && name == "Island Center" &&
        executable == "IslandCenter" && bundleID == id &&
        purpose == "Для измерения координат Live Activities и контроля положения остальных значков в строке меню."
    }
}

@MainActor final class InstanceGate {
    enum Result {
        case ready([String])
        case blocked(String)
    }
    private var runtimeDescriptor: Int32 = -1
    private var upgradeDescriptor: Int32 = -1
    private func acquire(_ name: String) -> Int32? {
        let home = FileManager.default.urls(for:.applicationSupportDirectory,in:.userDomainMask).first
        guard let directory = home?.appendingPathComponent("media.semenov.islandcenter",isDirectory:true) else {return nil}
        do { try FileManager.default.createDirectory(at:directory,withIntermediateDirectories:true,attributes:[.posixPermissions:0o700]) }
        catch {return nil}
        let url = directory.appendingPathComponent(name)
        let fd = open(url.path,O_CREAT | O_RDWR | O_CLOEXEC | O_NOFOLLOW,mode_t(0o600))
        guard fd >= 0 else {return nil}
        guard flock(fd,LOCK_EX | LOCK_NB) == 0 else {close(fd);return nil}
        return fd
    }
    private func releaseUpgrade() {
        if upgradeDescriptor >= 0 {
            flock(upgradeDescriptor,LOCK_UN)
            close(upgradeDescriptor)
            upgradeDescriptor = -1
        }
    }
    func release() {
        if runtimeDescriptor >= 0 {
            flock(runtimeDescriptor,LOCK_UN)
            close(runtimeDescriptor)
            runtimeDescriptor = -1
        }
        releaseUpgrade()
    }
    private func peers() -> [NSRunningApplication] {
        NSRunningApplication.runningApplications(withBundleIdentifier:InstancePolicy.id).filter {
            $0.processIdentifier != ProcessInfo.processInfo.processIdentifier && !$0.isTerminated
        }
    }
    private var verificationFailure = "не удалось определить версию"
    private var verificationRetryable = false
    private func verifiedOld(_ app:NSRunningApplication) -> String? {
        verificationRetryable = false
        guard app.bundleIdentifier == InstancePolicy.id, let root = app.bundleURL?.resolvingSymlinksInPath(),
              let executable = app.executableURL?.resolvingSymlinksInPath() else {
            verificationFailure = "не совпадает идентификатор или путь";return nil
        }
        let expected = root.appendingPathComponent("Contents/MacOS/IslandCenter").resolvingSymlinksInPath()
        guard executable.path == expected.path, let bundle = Bundle(url:root) else {
            verificationFailure = "путь исполняемого файла не соответствует приложению";return nil
        }
        func info(_ key:String) -> String { bundle.object(forInfoDictionaryKey:key) as? String ?? "" }
        let version = info("CFBundleShortVersionString")
        guard InstancePolicy.approved(version:version,build:info("CFBundleVersion"),
            name:info("CFBundleName"),executable:info("CFBundleExecutable"),
            bundleID:info("CFBundleIdentifier"),purpose:info("NSAccessibilityUsageDescription")),
            info("CFBundlePackageType") == "APPL" else {
            verificationFailure = "версия/сборка или метаданные не совпадают (версия \(version))";return nil
        }
        // Verify the identity of the actual running executable, not merely
        // a matching process name or a copy of Info.plist.
        var code: SecCode?
        var req: SecRequirement?
        let flags = SecCSFlags(rawValue:0)
        let attrs = [kSecGuestAttributePid as String:NSNumber(value:app.processIdentifier)] as CFDictionary
        let requirement = "identifier \"media.semenov.islandcenter\""
        let guestStatus = SecCodeCopyGuestWithAttributes(nil,attrs,flags,&code)
        guard guestStatus == errSecSuccess, let code else {
            verificationRetryable = true
            verificationFailure = "сведения о подписи процесса недоступны (\(guestStatus))";return nil
        }
        let reqStatus = SecRequirementCreateWithString(requirement as CFString,flags,&req)
        guard reqStatus == errSecSuccess, let req else {
            verificationFailure = "не удалось создать проверку идентификатора (\(reqStatus))";return nil
        }
        let dynamicStatus = SecCodeCheckValidity(code,flags,req)
        guard dynamicStatus == errSecSuccess else {
            verificationFailure = "подпись работающего процесса не подтверждена (\(dynamicStatus))";return nil
        }
        // Bind the running code to the on-disk bundle whose version we read.
        var disk: SecStaticCode?
        var runningStatic: SecStaticCode?
        var runningRequirement: SecRequirement?
        let runningStatus = SecCodeCopyStaticCode(code,flags,&runningStatic)
        guard runningStatus == errSecSuccess, let runningStatic else {
            verificationFailure = "не удалось проверить код процесса (\(runningStatus))";return nil
        }
        let requirementStatus = SecCodeCopyDesignatedRequirement(runningStatic,flags,&runningRequirement)
        guard requirementStatus == errSecSuccess, let runningRequirement else {
            verificationFailure = "не удалось проверить идентичность процесса (\(requirementStatus))";return nil
        }
        let diskStatus = SecStaticCodeCreateWithPath(root as CFURL,flags,&disk)
        guard diskStatus == errSecSuccess, let disk else {
            verificationFailure = "не удалось проверить bundle на диске (\(diskStatus))";return nil
        }
        let idStatus = SecStaticCodeCheckValidity(disk,flags,req)
        guard idStatus == errSecSuccess else {
            verificationFailure = "подпись bundle не подтверждена (\(idStatus))";return nil
        }
        let match = SecStaticCodeCheckValidity(disk,flags,runningRequirement)
        guard match == errSecSuccess else {
            verificationFailure = "код процесса и bundle на диске не совпадают (\(match))";return nil
        }
        return version
    }
    func prepare() async -> Result {
        guard Bundle.main.bundleIdentifier == InstancePolicy.id else {
            return .blocked("Не подтверждён идентификатор этого экземпляра. Новая копия не запущена.")
        }
        // Old 1.8 owns running.lock until it exits. A separate lock
        // serializes the upgrade without requiring its runtime lock first.
        guard let upgrade = acquire("upgrade.lock") else {
            return .blocked("Обновление Island Center уже выполняется. Вторая копия не стартует.")
        }
        upgradeDescriptor = upgrade
        defer {releaseUpgrade()}
        let deadline = Date().addingTimeInterval(10)
        var requested = Set<pid_t>()
        var versions = Set<String>()
        var firstVerificationFailure: [pid_t:Date] = [:]
        upgradeLoop: while Date() < deadline {
            let existing = peers()
            if existing.isEmpty {
                if runtimeDescriptor < 0 {
                    guard let runtime = acquire("running.lock") else {
                        try? await Task.sleep(nanoseconds:150_000_000)
                        continue
                    }
                    runtimeDescriptor = runtime
                }
                // AppKit/WindowServer removes the old process's status items
                // on exit. Allow the menu bar to settle before creating ours.
                try? await Task.sleep(nanoseconds:250_000_000)
                if peers().isEmpty {return .ready(versions.sorted())}
                continue
            }
            // Validate every peer before requesting termination of ANY.
            var validated: [(NSRunningApplication,String)] = []
            for app in existing {
                if app.isTerminated {continue}
                guard let version = verifiedOld(app) else {
                    if app.isTerminated {continue}
                    // Process identity may not yet be published just after
                    // launch. Retry only an unavailable guest lookup, never
                    // a failed signature or mismatched metadata.
                    let first = firstVerificationFailure[app.processIdentifier] ?? Date()
                    firstVerificationFailure[app.processIdentifier] = first
                    if verificationRetryable && Date().timeIntervalSince(first) < 2.5 {
                        try? await Task.sleep(nanoseconds:220_000_000)
                        continue upgradeLoop
                    }
                    return .blocked("Не удалось подтвердить старую копию Island Center: \(verificationFailure). Она не будет завершена. Новая копия не запущена.")
                }
                firstVerificationFailure.removeValue(forKey:app.processIdentifier)
                validated.append((app,version))
            }
            for (app,version) in validated where !requested.contains(app.processIdentifier) {
                if app.isTerminated {continue}
                if !app.terminate() && !app.isTerminated {
                    return .blocked("Island Center \(version) не принял обычное завершение. Принудительно закрывать его не будем; новая копия не запущена.")
                }
                requested.insert(app.processIdentifier)
                versions.insert(version)
            }
            try? await Task.sleep(nanoseconds:150_000_000)
        }
        if requested.isEmpty {
            return .blocked("Не удалось получить блокировку единственного экземпляра Island Center. Новая копия не запущена.")
        }
        return .blocked("Предыдущая копия Island Center не завершилась за 10 секунд. Новая копия не запущена, чтобы не создавать два отступа.")
    }
}

// The system prompt is requested at most once for this signed build.
// Ad-hoc signing can change the designated requirement after a rebuild.
struct PermissionAttempt {
    static func shouldAutoRequest(trusted: Bool, identity: String, attempted: String?) -> Bool {
        !trusted && identity != attempted
    }
    static func currentIdentity() -> String {
        let version = Bundle.main.object(forInfoDictionaryKey:"CFBundleShortVersionString") as? String ?? "?"
        let build = Bundle.main.object(forInfoDictionaryKey:"CFBundleVersion") as? String ?? "?"
        var code: SecStaticCode?
        var req: SecRequirement?
        var text: CFString?
        let flags = SecCSFlags(rawValue:0)
        if SecStaticCodeCreateWithPath(Bundle.main.bundleURL as CFURL,flags,&code) == errSecSuccess, let code,
           SecCodeCopyDesignatedRequirement(code,flags,&req) == errSecSuccess, let req,
           SecRequirementCopyString(req,flags,&text) == errSecSuccess, let text {
            return version + ":" + build + ":" + (text as String)
        }
        return version + ":" + build
    }
}
