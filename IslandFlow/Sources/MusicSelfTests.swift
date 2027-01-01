import Foundation
import Combine

// Deterministic URLSession protocol: exercises the production asynchronous request path;
// does not bind a socket or access the real Music Flow server or Keychain.
private final class StubMusicProtocol: URLProtocol {
    static let lock = NSLock()
    static var requests: [URLRequest] = []
    static var replies: [(Int, String)] = []
    static func reset(_ values: [(Int, String)]) {
        lock.lock(); defer { lock.unlock() }
        requests = []; replies = values
    }
    static func count() -> Int {
        lock.lock(); defer { lock.unlock() }; return requests.count
    }
    static func allRequests() -> [URLRequest] {
        lock.lock(); defer { lock.unlock() }; return requests
    }
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        Self.lock.lock()
        Self.requests.append(request)
        let reply = Self.replies.isEmpty ? (500, "{}") : Self.replies.removeFirst()
        Self.lock.unlock()
        let response = HTTPURLResponse(url: request.url!, statusCode: reply.0, httpVersion: "HTTP/1.1", headerFields: ["Content-Type": "application/json"])!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(reply.1.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
    override func stopLoading() {}
}

enum MusicSelfTests {
    private static func wait(_ condition: () -> Bool, seconds: TimeInterval = 5) {
        let until = Date().addingTimeInterval(seconds)
        while !condition() && Date() < until {
            _ = RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.01))
        }
        precondition(condition(), "Music Flow timed out")
    }
    private static func spin(_ seconds: TimeInterval) {
        let until = Date().addingTimeInterval(seconds)
        while Date() < until { _ = RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.01)) }
    }
    static func run() {
        let token = String(repeating: "a", count: 32)
        precondition(MusicRemote.pollInterval(online: true, relevantTrack: true, expanded: false, pending: false) == 3)
        precondition(MusicRemote.pollInterval(online: true, relevantTrack: false, expanded: false, pending: false) == 8)
        precondition(MusicRemote.pollInterval(online: true, relevantTrack: true, expanded: true, pending: false) == 1)
        precondition(MusicRemote.pollInterval(online: false, relevantTrack: false, expanded: true, pending: false) == 8)
        precondition(MusicEndpoint(port: 8765, token: token) != nil)
        precondition(MusicEndpoint(port: 8766, token: token) != nil)
        precondition(MusicEndpoint(port: 443, token: token) == nil)
        precondition(MusicEndpoint(port: 8766, token: token.uppercased()) == nil)
        precondition(MusicEndpoint(port: 8766, token: token + "\r\n") == nil)
        let endpoint = MusicEndpoint(port: 8766, token: token)!
        for action in MusicAction.allCases {
            let req = endpoint.request(action)
            precondition(req.url?.absoluteString == "http://127.0.0.1:8766/api/command")
            precondition(req.httpMethod == "POST")
            precondition(req.value(forHTTPHeaderField: "Authorization") == "Bearer " + token)
            let json = try! JSONSerialization.jsonObject(with: req.httpBody!) as! [String: Any]
            precondition(json["action"] as? String == action.rawValue && json["value"] is NSNull)
        }
        precondition(endpoint.request().httpMethod == "GET")
        let now = Date()
        let pending = PendingMusicCommand(id: "one", expires: now.addingTimeInterval(1))
        precondition(pending.evaluate(MusicResult(id: "other", ok: true, error: nil), now: now) == .waiting)
        precondition(pending.evaluate(MusicResult(id: "one", ok: true, error: nil), now: now) == .success)
        precondition(pending.evaluate(MusicResult(id: "one", ok: false, error: "failed"), now: now) == .failure)
        precondition(pending.evaluate(nil, now: now.addingTimeInterval(2)) == .timeout)

        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [StubMusicProtocol.self]
        let session = URLSession(configuration: config)
        let defaults = UserDefaults(suiteName: "media.semenov.islandflow.tests." + UUID().uuidString)!
        var feedbackNow = Date()
        let remote = MusicRemote(defaults: defaults, session: session, feedbackClock: { feedbackNow })
        let initial = #"{ "online":true,"state":{"track":{"title":"First","artist":"Artist"},"playing":false,"progress":14,"duration":28,"volume":20} }"#
        let stale = #"{ "online":true,"state":{"track":{"title":"First","artist":"Artist"},"playing":false},"result":{"id":"stale","ok":true} }"#
        let confirmed = #"{ "online":true,"state":{"track":{"title":"First","artist":"Artist"},"playing":true},"result":{"id":"c1","ok":true} }"#
        StubMusicProtocol.reset([(200, initial), (200, #"{"id":"c1"}"#), (200, stale), (200, confirmed),
                                 (200, #"{"id":"c2"}"#), (200, #"{"online":true,"state":{"playing":true},"result":{"id":"c2","ok":false,"error":"denied"}}"#),
                                 (200, confirmed), (200, confirmed), (200, confirmed), (401, "{}")])
        remote.setVisible(true); spin(0.1)
        precondition(StubMusicProtocol.count() == 0 && !remote.canControl)
        remote.setVisible(false); remote.installTestEndpoint(endpoint); spin(0.1)
        precondition(StubMusicProtocol.count() == 0)
        remote.setVisible(true)
        wait { remote.online }
        precondition(remote.canControl && remote.trackTitle == "First" && remote.artist == "Artist" && remote.progressFraction == 0.5)
        let beforeHover = StubMusicProtocol.count()
        for _ in 0..<8 { remote.setExpanded(true); remote.setExpanded(false) }
        spin(0.2)
        precondition(StubMusicProtocol.count() == beforeHover, "Hover caused request burst")
        remote.send(.toggle)
        precondition(remote.pending && !remote.canControl && !remote.playing)
        remote.send(.next) // disabled while command pending
        wait { StubMusicProtocol.count() >= 3 }
        precondition(remote.pending && !remote.playing, "Stale result acknowledged or optimistic playback")
        wait { !remote.pending }
        precondition(remote.playing && remote.canControl)
        remote.send(.next)
        wait { !remote.pending }
        precondition(remote.message == "Плеер отклонил команду" && remote.playing)
        feedbackNow = feedbackNow.addingTimeInterval(7)
        remote.refresh()
        wait { remote.message == "Подключён" }
        precondition(remote.canControl, "Recovered state was held by stale command error")
        var publishes = 0
        let observation = remote.objectWillChange.sink { _ in publishes += 1 }
        let countBeforeIdentical = StubMusicProtocol.count()
        remote.refresh()
        wait { StubMusicProtocol.count() > countBeforeIdentical }
        spin(0.15)
        precondition(publishes == 0, "Identical status caused a redundant observable UI change")
        observation.cancel()
        remote.setSuspended(true)
        precondition(!remote.online && !remote.canControl)
        let countWhileSleeping = StubMusicProtocol.count()
        spin(1.2)
        precondition(StubMusicProtocol.count() == countWhileSleeping, "Sleep triggered polling")
        remote.setSuspended(false)
        wait { remote.online }
        precondition(remote.canControl)
        remote.setVisible(false)
        precondition(remote.status == nil && !remote.pending, "Hidden Music Flow retained stale state")
        let count = StubMusicProtocol.count()
        spin(1.2)
        precondition(StubMusicProtocol.count() == count)
        remote.setVisible(true)
        precondition(!remote.online && !remote.canControl, "Stale controls available on resume")
        wait { remote.message == "Код подключения не принят" }
        precondition(!remote.online && !remote.canControl)
        let requests = StubMusicProtocol.allRequests()
        precondition(requests.filter({ $0.httpMethod == "POST" }).count == 2)
        precondition(requests.allSatisfy({ $0.url?.host == "127.0.0.1" && $0.url?.port == 8766 }))
        precondition(requests.allSatisfy({ $0.value(forHTTPHeaderField: "Authorization") == "Bearer " + token }))
        let end = requests.count
        spin(1.1)
        precondition(StubMusicProtocol.count() == end, "Auth failures should not retry")
        remote.setVisible(false)

        // Real URLSession redirect delegate explicitly returns nil rather than forwarding credentials.
        let request = endpoint.request()
        let task = session.dataTask(with: request)
        var vetoed = false
        let redirect = NoRedirect()
        redirect.urlSession(session, task: task,
            willPerformHTTPRedirection: HTTPURLResponse(url: request.url!, statusCode: 302, httpVersion: nil, headerFields: nil)!,
            newRequest: URLRequest(url: URL(string: "https://example.invalid/")!)) { value in vetoed = value == nil }
        task.cancel()
        precondition(vetoed)
        print("Music Flow: endpoint restrictions, request contract, no hidden/suspended or hover-burst polling, identical status deduplication, acknowledgement, stale/failure/recovery/auth, redirect, timer and controls: PASS")
    }
}
