import Foundation
import Security
import SwiftUI

enum MusicAction: String, CaseIterable {
    case previous, toggle, next
}
struct MusicTrack: Decodable, Equatable {
    let title: String?
    let artist: String?
    var artwork: Data? = nil
    // Music Flow's JSON contract stays unchanged. Artwork is local-only.
    private enum CodingKeys: String, CodingKey { case title, artist }
}
struct MusicState: Decodable, Equatable {
    let track: MusicTrack?
    let playing: Bool?
    let progress: Double?
    let duration: Double?
    let volume: Double?
}
struct MusicResult: Decodable, Equatable {
    let id: String
    let ok: Bool
    let error: String?
}
struct MusicStatus: Decodable, Equatable {
    let online: Bool
    let state: MusicState?
    let result: MusicResult?
}
struct MusicCommandReceipt: Decodable, Equatable { let id: String }
struct MusicEndpoint: Equatable {
    let port: Int
    let token: String
    init?(port: Int, token: String) {
        guard [8765, 8766].contains(port),
              token.utf8.count == 32,
              token.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) })
        else { return nil }
        self.port = port; self.token = token
    }
    func request(_ action: MusicAction? = nil) -> URLRequest {
        // Never accepts a user-supplied host, scheme, query, or path.
        var request = URLRequest(url: URL(string: "http://127.0.0.1:\(port)/api/\(action == nil ? "status" : "command")")!)
        request.timeoutInterval = 3
        request.cachePolicy = .reloadIgnoringLocalCacheData
        request.setValue("Bearer " + token, forHTTPHeaderField: "Authorization")
        if let action {
            request.httpMethod = "POST"
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try! JSONSerialization.data(withJSONObject: ["action": action.rawValue, "value": NSNull()])
        }
        return request
    }
}
final class NoRedirect: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}
enum MusicKeychain {
    private static let key: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "media.semenov.islandflow.musicflow",
        kSecAttrAccount as String: "remote-token"
    ]
    static func read() -> String? {
        var query = key
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var item: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &item) == errSecSuccess,
              let data = item as? Data else { return nil }
        return String(data: data, encoding: .utf8)
    }
    static func save(_ token: String) -> Bool {
        let data = Data(token.utf8)
        let attrs = [kSecValueData as String: data]
        let update = SecItemUpdate(key as CFDictionary, attrs as CFDictionary)
        if update == errSecSuccess { return true }
        guard update == errSecItemNotFound else { return false }
        var add = key; add[kSecValueData as String] = data
        return SecItemAdd(add as CFDictionary, nil) == errSecSuccess
    }
    static func remove() -> Bool {
        let status = SecItemDelete(key as CFDictionary)
        return status == errSecSuccess || status == errSecItemNotFound
    }
}
enum CommandAck: Equatable { case waiting, success, failure, timeout }
struct PendingMusicCommand {
    var id: String?
    let expires: Date
    func evaluate(_ result: MusicResult?, now: Date) -> CommandAck {
        if let id, let result, result.id == id { return result.ok ? .success : .failure }
        return now >= expires ? .timeout : .waiting
    }
}
final class MusicRemote: ObservableObject {
    @Published private(set) var status: MusicStatus?
    @Published private(set) var configured = false
    @Published private(set) var pending = false
    @Published private(set) var message = "Не подключён"
    private let defaults: UserDefaults
    private let session: URLSession
    private let feedbackClock: () -> Date
    private var endpoint: MusicEndpoint?
    private var pendingCommand: PendingMusicCommand?
    private var task: URLSessionDataTask?
    private var timer: Timer?
    private var generation = 0
    private var visible = false
    private var suspended = false
    private var expanded = false
    private var invalidCredentials = false
    private var feedbackUntil: Date?
    private var feedbackActive: Bool { feedbackUntil.map { feedbackClock() < $0 } ?? false }
    private static let preferenceKey = "MusicFlow.port"

    init(defaults: UserDefaults = .standard, session: URLSession? = nil, feedbackClock: @escaping () -> Date = Date.init) {
        self.defaults = defaults; self.feedbackClock = feedbackClock
        if let session { self.session = session }
        else {
            let config = URLSessionConfiguration.ephemeral
            config.urlCache = nil
            config.httpCookieStorage = nil
            config.urlCredentialStorage = nil
            config.httpShouldSetCookies = false
            config.connectionProxyDictionary = [:]
            config.timeoutIntervalForRequest = 3
            config.timeoutIntervalForResource = 4
            self.session = URLSession(configuration: config, delegate: NoRedirect(), delegateQueue: nil)
        }
    }
    var selectedPort: Int { endpoint?.port ?? ([8765, 8766].contains(defaults.integer(forKey: Self.preferenceKey)) ? defaults.integer(forKey: Self.preferenceKey) : 8766) }
    var online: Bool { status?.online == true && !invalidCredentials }
    var canControl: Bool { visible && !suspended && online && !pending }
    var trackTitle: String? { online ? status?.state?.track?.title : nil }
    var artist: String? { online ? status?.state?.track?.artist : nil }
    var playing: Bool { online && status?.state?.playing == true }
    private var relevantTrack: Bool { playing || !(trackTitle?.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ?? true) }
    private func publishStatus(_ value: MusicStatus?) { if status != value { status = value } }
    private func publishMessage(_ value: String) { if message != value { message = value } }
    var progressFraction: Double? {
        guard online, let position = status?.state?.progress, let duration = status?.state?.duration,
              position.isFinite, duration.isFinite, duration > 0 else { return nil }
        return min(1, max(0, position / duration))
    }
    // Called after launch on the main thread. No Keychain read or polling without a saved port.
    func restore() {
        let port = defaults.integer(forKey: Self.preferenceKey)
        guard [8765, 8766].contains(port) else { return }
        guard let token = MusicKeychain.read(), let saved = MusicEndpoint(port: port, token: token) else {
            publishMessage("Проверь код подключения Music Flow"); return
        }
        use(saved)
    }
    @discardableResult func configure(port: Int, token: String) -> Bool {
        guard let next = MusicEndpoint(port: port, token: token), MusicKeychain.save(token) else { return false }
        defaults.set(port, forKey: Self.preferenceKey)
        use(next)
        return true
    }
    @discardableResult func disconnect() -> Bool {
        guard MusicKeychain.remove() else { return false }
        defaults.removeObject(forKey: Self.preferenceKey)
        use(nil); return true
    }
    // Test harness invokes identical transport/state machine without reading or writing user Keychain.
    func installTestEndpoint(_ value: MusicEndpoint) { use(value) }
    private func use(_ value: MusicEndpoint?) {
        generation += 1; task?.cancel(); task = nil; clearTimer()
        endpoint = value; configured = value != nil
        invalidCredentials = false; publishStatus(nil); feedbackUntil = nil
        pendingCommand = nil; pending = false
        publishMessage(value == nil ? "Не подключён" : "Подключаемся…")
        if visible { refresh() }
    }
    func setVisible(_ value: Bool) {
        guard value != visible else { return }
        visible = value
        clearTimer()
        if visible {
            // A previously visible status can be stale by the time the window is shown again.
            if configured && !invalidCredentials && !pending {
                publishStatus(nil); feedbackUntil = nil; publishMessage("Подключаемся…")
            }
            refresh()
        } else {
            generation += 1
            task?.cancel(); task = nil
            publishStatus(nil)
            pendingCommand = nil; pending = false; feedbackUntil = nil
            if configured && !invalidCredentials { publishMessage("Приостановлено") }
        }
    }
    func setSuspended(_ value: Bool) {
        guard suspended != value else { return }
        suspended = value; clearTimer()
        if value {
            generation += 1; task?.cancel(); task = nil
            publishStatus(nil)
            if pending {
                pending = false; pendingCommand = nil
                feedbackUntil = feedbackClock().addingTimeInterval(6)
                publishMessage("Нет подтверждения команды")
            } else if configured && !invalidCredentials { publishMessage("Экран спит") }
        } else if visible && configured && !invalidCredentials {
            if !feedbackActive { publishMessage("Подключаемся…") }
            refresh()
        }
    }
    func setExpanded(_ value: Bool) {
        guard value != expanded else { return }
        expanded = value
        // Hover only changes the next poll interval; it must not create network bursts.
        if visible && task == nil { schedule() }
    }
    private func clearTimer() { timer?.invalidate(); timer = nil }
    static func pollInterval(online: Bool, relevantTrack: Bool, expanded: Bool, pending: Bool) -> TimeInterval {
        pending ? 1 : (!online ? 8 : (expanded ? 1 : (relevantTrack ? 3 : 8)))
    }
    private func schedule() {
        clearTimer()
        guard visible, !suspended, endpoint != nil, !invalidCredentials else { return }
        let delay = Self.pollInterval(online: online, relevantTrack: relevantTrack, expanded: expanded, pending: pending)
        let next = Timer(timeInterval: delay, repeats: false) { [weak self] _ in self?.refresh() }
        next.tolerance = pending ? 0.05 : delay * 0.1
        timer = next
        RunLoop.main.add(next, forMode: .common)
    }
    private func finish(_ ack: CommandAck) {
        guard ack != .waiting else { return }
        pendingCommand = nil; pending = false
        switch ack {
        case .success:
            feedbackUntil = nil; publishMessage(online ? "Подключён" : "Плеер не подключён")
        case .failure:
            feedbackUntil = feedbackClock().addingTimeInterval(6); publishMessage("Плеер отклонил команду")
        case .timeout:
            feedbackUntil = feedbackClock().addingTimeInterval(6); publishMessage("Нет подтверждения команды")
        case .waiting: break
        }
    }
    func refresh() {
        clearTimer()
        guard visible, !suspended, let endpoint, task == nil, !invalidCredentials else { return }
        let revision = generation
        task = session.dataTask(with: endpoint.request()) { [weak self] data, response, error in
            DispatchQueue.main.async {
                guard let self, self.generation == revision else { return }
                self.task = nil
                let http = (response as? HTTPURLResponse)?.statusCode
                if http == 401 || http == 403 {
                    self.publishStatus(nil); self.invalidCredentials = true; self.feedbackUntil = nil
                    self.pending = false; self.pendingCommand = nil
                    self.publishMessage("Код подключения не принят")
                } else if error == nil, http == 200, let data, data.count <= 4_000_000,
                          let decoded = try? JSONDecoder().decode(MusicStatus.self, from: data) {
                    self.publishStatus(decoded)
                    if let command = self.pendingCommand {
                        let ack = command.evaluate(decoded.result, now: Date())
                        if ack == .waiting { self.publishMessage("Ждём подтверждения…") }
                        else { self.finish(ack) }
                    } else if !self.feedbackActive {
                        self.feedbackUntil = nil
                        self.publishMessage(decoded.online ? "Подключён" : "Плеер не подключён")
                    }
                } else {
                    self.publishStatus(nil)
                    if let command = self.pendingCommand {
                        self.finish(command.evaluate(nil, now: Date()))
                    }
                    if self.pending { self.publishMessage("Ждём подтверждения…") }
                    else if !self.feedbackActive { self.feedbackUntil = nil; self.publishMessage("Music Flow недоступен") }
                }
                self.schedule()
            }
        }
        task?.resume()
    }
    func send(_ action: MusicAction) {
        guard canControl, let endpoint else { return }
        // Invalidate an old status read before sending; stale callbacks cannot overwrite a command.
        generation += 1; task?.cancel(); task = nil; clearTimer()
        let revision = generation
        pending = true; feedbackUntil = nil
        pendingCommand = PendingMusicCommand(id: nil, expires: Date().addingTimeInterval(10))
        publishMessage("Отправляем команду…")
        task = session.dataTask(with: endpoint.request(action)) { [weak self] data, response, error in
            DispatchQueue.main.async {
                guard let self, self.generation == revision else { return }
                self.task = nil
                let http = (response as? HTTPURLResponse)?.statusCode
                if http == 401 || http == 403 {
                    self.publishStatus(nil); self.invalidCredentials = true; self.feedbackUntil = nil
                    self.pending = false; self.pendingCommand = nil; self.publishMessage("Код подключения не принят")
                } else if error == nil, let http, (200...299).contains(http), let data, data.count <= 65_536,
                          let receipt = try? JSONDecoder().decode(MusicCommandReceipt.self, from: data),
                          !receipt.id.isEmpty {
                    self.pendingCommand?.id = receipt.id
                    self.publishMessage("Ждём подтверждения…")
                } else {
                    // A transport error may mean the server applied the command without replying.
                    // Never automatically replay a playback toggle.
                    self.pending = false; self.pendingCommand = nil; self.publishStatus(nil)
                    self.feedbackUntil = self.feedbackClock().addingTimeInterval(6); self.publishMessage("Нет подтверждения команды")
                }
                self.refresh()
            }
        }
        task?.resume()
    }
    deinit { timer?.invalidate(); task?.cancel(); session.invalidateAndCancel() }
}
