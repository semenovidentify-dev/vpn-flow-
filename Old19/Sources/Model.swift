import AppKit
import Combine
import SwiftUI

enum Mode: String, CaseIterable {
    case apple = "Авто", music = "По музыке", size = "Вручную", off = "Как в macOS"
}
struct Monitor {
    let id: CGDirectDisplayID
    let screen: NSScreen
    let bounds: CGRect
    let scale: CGFloat
    static var current: Monitor? {
        guard let s = NSScreen.screens.first, let n = s.deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? NSNumber else { return nil }
        return Monitor(id:n.uint32Value,screen:s,bounds:CGDisplayBounds(n.uint32Value),scale:s.backingScaleFactor)
    }
}
@MainActor final class Model: NSObject, ObservableObject {
    @Published var text = "Проверяю строку меню…"
    @Published var trusted = ApplePill.allowed()
    @Published var interfaceReady = false
    @Published var permissionStatus = "Проверяю разрешение интерфейса Apple"
    private var permissionDeadline: Date?
    private var promptedThisLaunch = false
    var permissionRetryAvailable: Bool {
        (!trusted && permissionDeadline == nil) || permissionStatus.contains("отклонил")
    }
    private func permissionState(_ value: String) {
        if permissionStatus != value {permissionStatus = value}
    }
    private func setInterfaceReady(_ value: Bool) {
        if interfaceReady == value {return}
        interfaceReady = value
        if !value {closePopup();nativeMusic = nil}
        updateMouseObservers()
    }
    @Published var coordinates = ""
    @Published var failed = false
    @Published var centered = false
    @Published var mode = Mode(rawValue: UserDefaults.standard.string(forKey:"mode") ?? "") ?? .apple {
        didSet {UserDefaults.standard.set(mode.rawValue, forKey:"mode");reset()}
    }
    @Published var quotas = UserDefaults.standard.object(forKey:"showQuota") as? Bool ?? true {
        didSet {
            UserDefaults.standard.set(quotas,forKey:"showQuota")
            if quotas {loadQuota()} else {snapshot = nil; closePopup()}
            updateMouseObservers()
            place()
        }
    }
    @Published var reading = false
    @Published var snapshot: CodexQuotaSnapshot?
    @Published var error: String?
    @Published var sampled: Date?
    @Published var detail = false {didSet {place()}}
    @Published var quotaWidth: CGFloat = 294
    @Published var popupStatus = "Откройте системный плеер Apple"
    @Published var estimatedFallback = UserDefaults.standard.object(forKey:"estimatedPopup") as? Bool ?? true {
        didSet {UserDefaults.standard.set(estimatedFallback,forKey:"estimatedPopup")}
    }
    @Published var fallbackOffset = UserDefaults.standard.object(forKey:"estimatedOffset") as? Double ?? 222 {
        didSet {UserDefaults.standard.set(fallbackOffset,forKey:"estimatedOffset")}
    }
    @Published var choosingMusic = false
    private var chosenMusicID: String?
    private var clickState = PopupClickState()
    private var nativeMusic: CGRect?
    private var observedLive: [MenuSample.Item] = []
    private var anchorSampled = Date.distantPast
    private let systemWindows = SystemPopupWindows()
    private var lastWindows: [CGWindowID:CGRect] = [:]
    private var beforeClick: [CGWindowID:CGRect] = [:]
    private var sawActualWindow = false
    private var lastActualRect: CGRect?
    private var lastActualAt = Date.distantPast
    private var nextPopupPoll = Date.distantPast
    private var inputTimer: Timer?
    private var priorLeft = false, priorRight = false
    private var mouseDeduper = MousePressDeduper()
    @Published var inputDiagnostic = "Жду координаты капсулы"
    private var fixtureVisible = false
    private var fixtureTimeoutLogged = false
    private var fixturePollCount = 0
    private var fixtureMode: Bool {
#if TESTING
        CommandLine.arguments.contains("--popup-fixture-ci")
#else
        false
#endif
    }
    private var permissionFixtureMode: Bool {
#if TESTING
        CommandLine.arguments.contains("--permission-fixture-ci")
#else
        false
#endif
    }
    private var gateFixtureMode: Bool {
#if TESTING
        CommandLine.arguments.contains("--gate-ci")
#else
        false
#endif
    }
    private var fixtureGrant = false
    private var fixturePromptCount = 0
    private var fixturePermissionReadyLogged = false
    private func checkPermission(prompt:Bool = false) -> Bool {
#if TESTING
        if permissionFixtureMode || gateFixtureMode {
            if prompt {
                fixturePromptCount += 1
                print("PERMISSION_PROMPT count=\(fixturePromptCount) observer=\(inputTimer != nil) spacer=\(!balance.geometry.isEmpty)")
                fflush(stdout)
                if permissionFixtureMode && fixturePromptCount == 1 {
                    Task { @MainActor [weak self] in
                        try? await Task.sleep(nanoseconds:1_100_000_000)
                        self?.fixtureGrant = true
                    }
                }
            }
            return fixtureGrant
        }
#endif
        return ApplePill.allowed(prompt:prompt)
    }
    private var mouseGlobal: Any?
    private var mouseLocal: Any?
    private var nativePopup: CGRect?
    var displaySettings: (() -> Void)?
    private let reader = PillReader()
    private let balance = Balance()
    private var adjust = Alignment()
    private var baseline: MenuSample?
    private var transient: Int = 0
    private let tile = Overlay(level: .floating)
    private var timer: Timer?
    private var quotaTimer: Timer?
    private var epoch = 0, missing = 0
    private var lastRead: Date?
    private var paused = false
    private var lastResetQuery: Date?
    private var nextSample = Date.distantPast
    private var grewGap = false
    private var retry = Date.distantPast
    func start() {
        let host = NSHostingView(rootView: Usage(model:self))
        host.sizingOptions = []
        tile.contentView = host
#if TESTING
        if permissionFixtureMode || gateFixtureMode {trusted = false}
        if permissionFixtureMode {UserDefaults.standard.removeObject(forKey:"nativeAXPromptIdentity.fixture")}
#endif
        updateMouseObservers()
        let nc = NSWorkspace.shared.notificationCenter
        nc.addObserver(self,selector:#selector(focusNotice(_:)),name:NSWorkspace.didActivateApplicationNotification,object:nil)
        for n in [NSWorkspace.willSleepNotification,NSWorkspace.screensDidSleepNotification,NSWorkspace.sessionDidResignActiveNotification] {
            nc.addObserver(self,selector:#selector(sleepNotice(_:)),name:n,object:nil)
        }
        for n in [NSWorkspace.didWakeNotification,NSWorkspace.screensDidWakeNotification,NSWorkspace.sessionDidBecomeActiveNotification] {
            nc.addObserver(self,selector:#selector(wakeNotice(_:)),name:n,object:nil)
        }
        NotificationCenter.default.addObserver(self,selector:#selector(screenNotice(_:)),name:NSApplication.didChangeScreenParametersNotification,object:nil)
        let t = Timer(timeInterval:0.32,repeats:true){ [weak self] _ in Task { @MainActor in self?.tick() } }
        RunLoop.main.add(t,forMode:.common)
        timer = t
        let q = Timer(timeInterval:30,repeats:true) { [weak self] _ in Task { @MainActor in self?.checkQuota() } }
        q.tolerance = 2
        RunLoop.main.add(q, forMode:.common)
        quotaTimer = q
        reset()
#if TESTING
        if fixtureMode, let d = Monitor.current {
            sampled = Date()
            snapshot = CodexQuotaSnapshot(windows:[CodexWindowQuota(used:25,minutes:300,reset:Date().addingTimeInterval(7200)),CodexWindowQuota(used:60,minutes:10080,reset:Date().addingTimeInterval(259200))],ordinaryUsageAllowed:true)
            let r = fixtureReport(d)
            observePopup(r,d)
            print("FIXTURE_ANCHOR \(r.musicPill!.midX) \(r.musicPill!.midY)")
            fflush(stdout)
            return
        }
#endif
        if quotas {loadQuota()}
        if trusted {
            permissionState("Разрешение подтверждено · проверяю интерфейс Apple")
        } else {
            permissionState("Нужен системный доступ к интерфейсу Apple")
            if quotas || mode != .off {
                Task { @MainActor [weak self] in
                    try? await Task.sleep(nanoseconds:350_000_000)
                    self?.requestNativePermission(manual:false)
                }
            }
        }
    }
    private func updateMouseObservers() {
        if let m = mouseGlobal {NSEvent.removeMonitor(m);mouseGlobal = nil}
        if let m = mouseLocal {NSEvent.removeMonitor(m);mouseLocal = nil}
        inputTimer?.invalidate();inputTimer = nil
        guard quotas && (interfaceReady || fixtureMode) else {return}
        priorLeft = CGEventSource.buttonState(.combinedSessionState,button:.left)
        priorRight = CGEventSource.buttonState(.combinedSessionState,button:.right)
        let poll = Timer(timeInterval:0.025,repeats:true) { [weak self] _ in
            Task { @MainActor in self?.pollInput() }
        }
        poll.tolerance = 0.004
        RunLoop.main.add(poll,forMode:.common)
        inputTimer = poll
        // The hosted fixture deliberately disables NSEvent callbacks,
        // so an observed panel proves polling rather than duplicate paths.
        if fixtureMode {return}
        mouseGlobal = NSEvent.addGlobalMonitorForEvents(matching:[.leftMouseDown,.rightMouseDown]) { [weak self] event in
            let point = NSEvent.mouseLocation
            let left = event.type == .leftMouseDown
            Task { @MainActor in self?.mouseDown(point,left:left,source:"NSEvent") }
        }
        mouseLocal = NSEvent.addLocalMonitorForEvents(matching:[.leftMouseDown,.rightMouseDown]) { [weak self] event in
            let point = NSEvent.mouseLocation
            self?.mouseDown(point,left:event.type == .leftMouseDown,source:"NSEvent local")
            return event
        }
    }
    private func pollInput() {
        guard quotas, !paused else {return}
        // Read only button states, never keys or event contents; no event tap.
        let left = CGEventSource.buttonState(.combinedSessionState,button:.left)
        let right = CGEventSource.buttonState(.combinedSessionState,button:.right)
        let risingLeft = left && !priorLeft, risingRight = right && !priorRight
#if TESTING
        if fixtureMode {
            fixturePollCount += 1
            if fixturePollCount % 40 == 0 || risingLeft || risingRight {
                print("FIXTURE_POLL \(fixturePollCount) L=\(left) rise=\(risingLeft) p=\(NSEvent.mouseLocation) anchor=\(String(describing:nativeMusic)) paused=\(paused)")
                fflush(stdout)
            }
        }
#endif
        priorLeft = left;priorRight = right
        if risingLeft || risingRight, nativeMusic != nil || choosingMusic || clickState.armed {
            mouseDown(NSEvent.mouseLocation,left:risingLeft,source:"CGEventSource")
        }
        if clickState.armed && Date() >= nextPopupPoll, let d = Monitor.current {
            nextPopupPoll = Date().addingTimeInterval(0.20)
            renderPopup(d,direct:nil,evidence:"",freshReport:false)
        }
    }
    @objc func focusNotice(_ note:Notification) {
        guard clickState.armed, clickState.elapsed(Date()) > 0.8,
              let app = note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication else {return}
        // System accessory hosts are part of opening the menu popup, not
        // evidence of leaving it. Regular app activation still closes.
        if app.activationPolicy != .regular,
           let path = app.executableURL?.path, path.hasPrefix("/System/Library/") {return}
        closePopup()
    }
    @objc func screenNotice(_ note:Notification) {reset()}
    @objc func sleepNotice(_ note:Notification) {paused = true; reset()}
    @objc func wakeNotice(_ note:Notification) {paused = false; reset();checkQuota()}
    func cleanup() {
        epoch += 1
        timer?.invalidate()
        quotaTimer?.invalidate()
        inputTimer?.invalidate()
        if let m = mouseGlobal {NSEvent.removeMonitor(m)}
        if let m = mouseLocal {NSEvent.removeMonitor(m)}
        NSWorkspace.shared.notificationCenter.removeObserver(self)
        NotificationCenter.default.removeObserver(self)
        balance.clear()
        baseline = nil
        transient = 0
        tile.orderOut(nil)
    }
    private func closePopup() {
        clickState.close()
        sawActualWindow = false
        lastActualRect = nil
        lastActualAt = .distantPast
        beforeClick.removeAll()
        hideQuota()
    }
    func beginChoosingMusic() {
        choosingMusic = true
        closePopup()
        popupStatus = "Нажмите именно музыкальную капсулу Apple"
    }
    private func mouseDown(_ p: CGPoint,left: Bool,source: String) {
        guard quotas, !paused, let d = Monitor.current else {return}
        let q = DisplayConversion.quartzPoint(p,appKit:d.screen.frame,quartz:d.bounds)
        let fresh = Date().timeIntervalSince(anchorSampled) < 8
        // Do not retain coordinates for unrelated clicks. Deduplicate only
        // relevant clicks seen by both monitor and public button polling.
        let relevant = clickState.armed || (fresh && (nativeMusic?.insetBy(dx:-1,dy:-1).contains(q) == true ||
            (choosingMusic && observedLive.contains(where:{$0.box.insetBy(dx:-1,dy:-1).contains(q)}))))
        guard relevant else {return}
        guard mouseDeduper.accept(point:q,left:left,now:Date()) else {return}
        if choosingMusic && fresh && left {
            let hits = observedLive.filter { $0.box.insetBy(dx:-1,dy:-1).contains(q) && !$0.id.isEmpty }
            if hits.count == 1, let hit = hits.first, observedLive.filter({ $0.id == hit.id }).count == 1 {
                chosenMusicID = hit.id
                nativeMusic = hit.box
                choosingMusic = false
            } else {return}
        }
        let anchor = left && fresh && nativeMusic?.insetBy(dx:-1,dy:-1).contains(q) == true
        let inPanel = nativePopup.map { r in
            r.insetBy(dx:-2,dy:-2).contains(q) ||
                MusicPopupPlacement.quotaBelow(popup:r,display:d.bounds)?.contains(q) == true
        } ?? false
        if anchor {
            if nativePopup != nil && !clickState.armed {closePopup();return}
            let wasArmed = clickState.armed
            clickState.click(anchor:true,withinPanel:false,now:Date())
            if wasArmed {closePopup();return}
            beforeClick = lastWindows
            sawActualWindow = false
            popupStatus = "Нажатие на музыку распознано · ищу окно"
            inputDiagnostic = "Нажатие подтверждено: " + source
            nextPopupPoll = Date().addingTimeInterval(0.22)
            nextSample = Date()
#if TESTING
            if fixtureMode {print("FIXTURE_CLICK \(source)");fflush(stdout)}
#endif
        } else if clickState.armed && !inPanel {closePopup()}
    }
    func hideQuota() {
        nativePopup = nil
        if detail {detail = false}
        tile.orderOut(nil)
#if TESTING
        if fixtureMode && fixtureVisible {fixtureVisible = false;print("FIXTURE_PANEL_HIDDEN \(tile.isVisible)");fflush(stdout)}
#endif
    }
    func checkQuota() {
        guard !paused, quotas else {return}
        let due = snapshot?.windows.compactMap(\.reset).first(where: {$0 <= Date()})
        if let d = due, d != lastResetQuery {lastResetQuery = d;loadQuota()}
        else if Date().timeIntervalSince(lastRead ?? .distantPast) >= 300 {loadQuota()}
    }
    var expired: Bool {
        guard let sampled else {return true}
        return Date().timeIntervalSince(sampled) >= 900 || snapshot?.windows.contains(where:{ ($0.reset ?? .distantFuture) <= Date() }) == true
    }
    func loadQuota() {
        guard quotas, !paused, !reading, !fixtureMode, !permissionFixtureMode, !gateFixtureMode else {return}
        lastRead = Date()
        reading = true
        CodexQuotaReader.read(source:nil) { [weak self] result in
            guard let self else {return}
            self.reading = false
            guard self.quotas else {return}
            switch result {
            case .available(let s): self.error = nil; self.sampled = Date(); self.snapshot = s
            case .unavailable(let msg): self.error = msg; if self.expired {self.snapshot = nil}
            }
        }
    }
    func status(_ value: String, ok: Bool = false) {
        if text != value { text = value }
        if centered != ok {centered = ok}
    }
    @Published var debugText = ""
    @Published var measuring = false
    @Published var gapEntry = String(UserDefaults.standard.object(forKey:"points") as? Double ?? 42)
    func applyWidth(_ change: Double = 0) {
        guard mode == .size, let d = Monitor.current,
              trusted, let n = Double(gapEntry.replacingOccurrences(of:",",with:".")),n.isFinite else {return}
        let value = min(d.bounds.width*0.42, max(0, ((n+change)*2).rounded()/2))
        gapEntry = String(value)
        UserDefaults.standard.set(value,forKey:"points")
        balance.clear()
        if value > 0 {balance.change(to:value)}
        status("Отступ \(value) пт. Положение проверяется визуально.")
        nextSample = Date().addingTimeInterval(0.65)
    }
    @Published var av: Bool = UserDefaults.standard.bool(forKey:"attachedAV") {
        didSet {UserDefaults.standard.set(av,forKey:"attachedAV"); if mode == .music {reset()}}
    }
    private var referenceWidth: CGFloat = 0
    private var calibrationTries = 0
    private func estimate(_ display: Monitor) {
        nextSample = Date().addingTimeInterval(0.9)
        guard !failed else {return}
        guard let x = balance.leftEdge else {
            if calibrationTries > 6 {fail("Отступ недоступен. Проверьте свободное место в строке меню.");return}
            calibrationTries += 1
            if referenceWidth == 0 {referenceWidth = 64;balance.change(to:referenceWidth)}
            return
        }
        let center = display.screen.frame.midX
        // Observed on the 30 pt menu bar: 8 pt margin, 59 pt music pill.
        let estimated = x - 37.5 - (av ? 62 : 0)
        let delta = estimated - center
        let stats = String(format: "Расчётное X  %.1f     ·     Центр  %.1f",estimated,center)
        if coordinates != stats {coordinates = stats}
        if abs(delta) <= 0.51 {
            calibrationTries = 0
            status("Отступ рассчитан для одной музыкальной капсулы шириной 59 пт. Проверьте положение визуально.")
            return
        }
        let next = referenceWidth + delta
        guard next > 0, next < display.screen.frame.width * 0.44, calibrationTries < 7 else {
            fail("Не удалось подобрать отступ. Выберите ручной режим.")
            return
        }
        calibrationTries += 1
        referenceWidth = next
        balance.change(to:next)
        status("Подбираю отступ для музыки…")
    }

    func manualTick() {
        let spans = balance.geometry
        let stats = spans.isEmpty ? "" : "Границы отступа  " + spans
        if coordinates != stats {coordinates = stats}
        nextSample = Date().addingTimeInterval(quotas && trusted ? 0.35 : 1)
        if (measuring || quotas), trusted, let display = Monitor.current,
           let pid = NSRunningApplication.runningApplications(withBundleIdentifier:ApplePill.owner).first?.processIdentifier {
            let token = epoch
            reader.sample(pid:pid,bounds:display.bounds) { [weak self] report in
                guard let self, self.epoch == token else {return}
                self.observePopup(report,display)
                let msg = (report?.trace ?? "Нет данных") + (report?.group.map {String(format:" · X %.1f",$0.midX)} ?? "")
                if self.debugText != msg {self.debugText = msg}
                if let r = report, let rect = r.group {
                    self.status(String(format:"Центр активности  %.1f   ·   Экран  %.1f",rect.midX,display.bounds.midX))
                }
            }
        }
    }
    func promptAccess() { requestNativePermission(manual:true) }
    private func requestNativePermission(manual: Bool) {
        guard !fixtureMode else {return}
        let identity = PermissionAttempt.currentIdentity()
        let key = permissionFixtureMode ? "nativeAXPromptIdentity.fixture" : (gateFixtureMode ? "nativeAXPromptIdentity.gateFixture" : "nativeAXPromptIdentity")
        let already = UserDefaults.standard.string(forKey:key)
        if !manual {
            guard !promptedThisLaunch, PermissionAttempt.shouldAutoRequest(trusted:checkPermission(),identity:identity,attempted:already) else {
                if !trusted {permissionState("Разрешение не подтверждено · доступен повторный запрос")}
                return
            }
        }
        let retryDenied = manual && trusted && permissionStatus.contains("отклонил")
        promptedThisLaunch = true
        UserDefaults.standard.set(identity,forKey:key)
        permissionDeadline = Date().addingTimeInterval(15)
        permissionState("Подтвердите системный запрос доступа Apple")
        // The native system API owns the prompt and the user's decision.
        // Never automate approval or open Settings on automatic first launch.
        _ = checkPermission(prompt:true)
        if checkPermission() {
            trusted = true
            permissionDeadline = nil
            permissionState("Разрешение подтверждено · проверяю интерфейс Apple")
            nextSample = Date()
        }
        if manual && (!trusted || retryDenied), !permissionFixtureMode, !gateFixtureMode,
           let url = URL(string:"x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility") {
            NSWorkspace.shared.open(url)
        }
    }

    func reset() {
        epoch += 1
        closePopup()
        nativeMusic = nil
        observedLive = []
        lastWindows.removeAll()
        balance.clear()
        baseline = nil
        transient = 0
        adjust = Alignment()
        missing = 0
        failed = false
        grewGap = false
        centered = false
        coordinates = ""
        nextSample = Date().addingTimeInterval(0.45)
        debugText = ""
        referenceWidth = 0
        calibrationTries = 0
        status(mode == .off ? "Отступ убран. Положение снова задаёт macOS." : "Ищу Live Activities в строке меню…")
        if mode == .size, !paused, trusted { applyWidth() }
        place()
    }
    private func fail(_ reason:String) {
        epoch += 1
        closePopup()
        nativeMusic = nil
        observedLive = []
        lastWindows.removeAll()
        balance.clear()
        baseline = nil
        transient = 0
        adjust = Alignment()
        failed = true
        retry = Date().addingTimeInterval(20)
        status(reason)
    }
#if TESTING
    private func fixtureReport(_ d: Monitor) -> MenuSample {
        let rect = CGRect(x:d.bounds.midX-30,y:d.bounds.minY+3,width:60,height:24)
        var r = MenuSample([.init(id:"live-activity-pill-com.apple.MediaRemoteUIService",box:rect)],bounds:d.bounds)
        r.musicPill = rect
        return r
    }
#endif
    private func tick() {
        guard !paused, Date() >= nextSample else {return}
#if TESTING
        if fixtureMode, let d = Monitor.current {
            // Simulate the real failure: expanded system AX tree times out.
            if clickState.armed && !fixtureTimeoutLogged {fixtureTimeoutLogged = true;print("FIXTURE_AX_TIMEOUT");fflush(stdout)}
            observePopup(clickState.armed ? nil : fixtureReport(d),d)
            nextSample = Date().addingTimeInterval(0.32)
            return
        }
#endif
        let currentPermission = checkPermission()
        if trusted != currentPermission {
            trusted = currentPermission
            permissionDeadline = nil
            setInterfaceReady(false)
            reset()
            permissionState(trusted ? "Разрешение подтверждено · проверяю интерфейс Apple" : "Разрешение не подтверждено · доступен повторный запрос")
            return
        }
        guard currentPermission else {
            setInterfaceReady(false)
            closePopup()
            nativeMusic = nil
            if let deadline = permissionDeadline {
                if Date() >= deadline {
                    permissionDeadline = nil
                    permissionState("Разрешение не подтверждено · доступен повторный запрос")
                }
            }
            status("Ожидаю разрешение Apple; отступ и наблюдение кликов не активны.")
            nextSample = Date().addingTimeInterval(0.5)
            return
        }
#if TESTING
        if permissionFixtureMode, let d = Monitor.current {
            observePopup(fixtureReport(d),d)
            if interfaceReady && !fixturePermissionReadyLogged {
                fixturePermissionReadyLogged = true
                print("PERMISSION_READY count=\(fixturePromptCount) observer=\(inputTimer != nil) trusted=\(trusted)")
                fflush(stdout)
            }
            nextSample = Date().addingTimeInterval(0.35)
            return
        }
#endif
        if mode == .music || mode == .off {
            guard let d = Monitor.current else {hideQuota();return}
            if mode == .music && nativePopup == nil && !clickState.armed {estimate(d)} else {nextSample = Date().addingTimeInterval(0.35)}
            if quotas, currentPermission, let pid = NSRunningApplication.runningApplications(withBundleIdentifier:ApplePill.owner).first?.processIdentifier {
                let token = epoch
                reader.sample(pid:pid,bounds:d.bounds) { [weak self] result in
                    guard let self, self.epoch == token else {return}
                    self.observePopup(result,d)
                }
            } else {closePopup();nativeMusic = nil}
            return
        }
        let approved = currentPermission
        if mode == .size {if !approved {closePopup();nativeMusic = nil};manualTick();return}
        guard approved else {
            closePopup();nativeMusic = nil
            status("Нужен доступ к положению значков в строке меню.")
            nextSample = Date().addingTimeInterval(1)
            return
        }
        if failed {
            if Date() >= retry && text.hasPrefix("При проверке изменилось") {reset();return}
            // Losing alignment does not disable quota observation; the native
            // pill may still be visible at its default macOS position.
            nextSample = Date().addingTimeInterval(0.5)
            if quotas, let display = Monitor.current,
               let pid = NSRunningApplication.runningApplications(withBundleIdentifier:ApplePill.owner).first?.processIdentifier {
                let token = epoch
                reader.sample(pid:pid,bounds:display.bounds) { [weak self] result in
                    guard let self, self.epoch == token else {return}
                    self.observePopup(result,display)
                }
            } else {closePopup()}
            return
        }
        guard let display = Monitor.current else {return}
        guard let pid = NSRunningApplication.runningApplications(withBundleIdentifier:ApplePill.owner).first?.processIdentifier else {
            handle(nil,display); return
        }
        let token = epoch
        reader.sample(pid:pid,bounds:display.bounds) { [weak self] result in
            guard let self, self.epoch == token else { return }
            self.handle(result,display)
        }
    }
    private func handle(_ report:MenuSample?, _ d:Monitor) {
        observePopup(report,d)
        let msg = (report?.trace ?? "Нет ответа MenuBarAgent") + (report.map { r in
            " · Значки " + r.neighbors.map { String(format:"%.1f", $0.box.midX) }.joined(separator:" ")
        } ?? "")
        if debugText != msg {debugText = msg}
        if report?.denied == true {
            setInterfaceReady(false)
            permissionDeadline = nil
            permissionState("MenuBarAgent отклонил чтение · доступен повторный запрос")
            if grewGap || adjust.locked {reset()}
            status("MenuBarAgent не вернул координаты. Можно выбрать «По музыке» без чтения строки меню.")
            nextSample = Date().addingTimeInterval(2)
            return
        }
        // An open popover can expand the AX tree beyond its bounded scan.
        // Never shift/remove a proven spacer just because that read timed out.
        if quotas && (clickState.armed || nativePopup != nil) {nextSample = Date().addingTimeInterval(0.35);return}
        guard let report, let rect = report.group else {
            missing += 1
            if missing < 3 {return}
            if grewGap && !adjust.locked {
                fail("При сдвиге активность исчезла. Убрал отступ. Освободите место в строке меню и повторите проверку.")
                return
            }
            grewGap = false
            balance.clear()
            adjust = Alignment()
            baseline = nil
            transient = 0
            if !coordinates.isEmpty {coordinates = ""}
            status(report == nil ? "macOS не вернула координаты. Проверьте «Универсальный доступ»." : "Жду Live Activities на основном экране. Включите музыку или запустите таймер.")
            nextSample = Date().addingTimeInterval(1.45)
            return
        }
        missing = 0
        if quotas && (report.musicPopup != nil || clickState.armed) {nextSample = Date().addingTimeInterval(0.35);return}
        guard report.valid else {fail("Между активностями есть другие значки. Отступ убран."); return}
        let delta = rect.midX - d.bounds.midX
        let stats = String(format: "Live Activities  %d    ·    X  %.1f    ·    Центр  %.1f    ·    Значков  %d",report.count,rect.midX,d.bounds.midX,report.neighbors.count)
        if coordinates != stats {coordinates = stats}
        if grewGap, let initial = baseline, !report.keptNeighbors(from:initial) {
            transient += 1
            if transient < 3 {return}
            let moved = initial.neighbors.filter { old in !report.neighbors.contains { $0.id == old.id && abs($0.box.midX-old.box.midX) <= 2 } }
            debugText += " · Сдвиг: " + moved.prefix(6).map { String(format:"%.1f", $0.box.midX) }.joined(separator:", ")
            fail("При проверке изменилось положение соседних значков. Отступ убран.")
            return
        }
        transient = 0
        let step = adjust.update(x:rect.midX,target:d.bounds.midX,width:d.bounds.width,scale:d.scale)
        switch step {
        case .width(let v):
            if !grewGap {
                guard !report.neighbors.isEmpty else {fail("Не удалось измерить соседние значки. Сдвиг отменён.");return}
                baseline = report
            }
            grewGap = true
            balance.change(to:v)
            status("Проверяю смещение. До центра \(Int(abs(delta).rounded())) пт.")
            nextSample = Date().addingTimeInterval(0.52)
        case .wait: break
        case .centered:
            grewGap = false
            baseline = nil
            status(String(format: "Активности Apple по центру. Отклонение %.1f пт.",abs(delta)),ok:true)
            nextSample = Date().addingTimeInterval(quotas ? 0.4 : 0.77)
        case .unsupported:
            fail("macOS не сдвинула Live Activities на нужное расстояние. Отступ убран.")
        }
    }
    private func setPopupStatus(_ message: String) {
        if popupStatus != message {popupStatus = message}
    }
    private func observePopup(_ report: MenuSample?, _ d: Monitor) {
        if report?.denied == true {
            setInterfaceReady(false)
            closePopup();nativeMusic = nil;observedLive = []
            permissionDeadline = nil
            permissionState("MenuBarAgent отклонил чтение · доступен повторный запрос")
            inputDiagnostic = "Доступ к координатам Apple отклонён"
            return
        }
        guard let r = report else {
            // Keep the last exact native frame while a bounded AX scan fails.
            // Independent button-state timer can now finish the click path.
            if clickState.armed && nativeMusic != nil {
                inputDiagnostic = "AX временно недоступен · сохранена рамка музыки"
                return
            }
            if Date().timeIntervalSince(anchorSampled) > 8 {
                closePopup();nativeMusic = nil;observedLive = []
                if !choosingMusic {setPopupStatus("Нет доступных координат Apple")}
            }
            return
        }
        if r.group != nil {
            if trusted || fixtureMode {
                setInterfaceReady(true)
                permissionState("Доступ подтверждён · интерфейс Apple отвечает")
            }
        } else if !interfaceReady && trusted {
            permissionState("Разрешение подтверждено · жду системную капсулу")
        }
        guard quotas else {closePopup();return}
        observedLive = r.liveItems
        let detected = r.musicPill ?? r.liveItems.first(where:{ $0.id == chosenMusicID })?.box
        if let box = detected {
            nativeMusic = box
            anchorSampled = Date()
            if !clickState.armed {inputDiagnostic = "Рамка музыки: \(Int(box.midX)), \(Int(box.midY))"}
        } else if Date().timeIntervalSince(anchorSampled) > 2.5 {
            closePopup();nativeMusic = nil
        }
        guard nativeMusic != nil else {
            if !choosingMusic {setPopupStatus("Музыкальная капсула не распознана · выберите её вручную")}
            return
        }
        renderPopup(d,direct:r.musicPopup,evidence:r.popupEvidence,freshReport:true)
    }
    private func renderPopup(_ d: Monitor,direct: CGRect?, evidence initialEvidence: String,freshReport: Bool) {
        guard quotas, let anchor = nativeMusic else {return}
        var popup = direct
        var evidence = initialEvidence
        let current = fixtureMode ? [:] : systemWindows.snapshot(anchor:anchor,display:d.bounds)
        if clickState.armed && popup == nil {
            let changed = current.filter { key, rect in beforeClick[key].map { $0 != rect } ?? true }
            if let detected = MusicPopupPlacement.select(pill:anchor,candidates:Array(changed.values),display:d.bounds) {
                popup = detected
                evidence = "Подтверждённое новое окно Apple"
            }
        }
        if !clickState.armed {lastWindows = current}
        if let actual = popup {
            sawActualWindow = true;lastActualRect = actual;lastActualAt = Date()
        } else if sawActualWindow {
            if Date().timeIntervalSince(lastActualAt) < 1.1 {
                popup = lastActualRect
                evidence = "Подтверждённое окно Apple"
            } else {closePopup()}
        }
        if popup == nil && clickState.estimateAllowed(now:Date(),enabled:estimatedFallback,actualWasSeen:sawActualWindow) {
            let offset = CGFloat(min(360,max(170,fallbackOffset)))
            let top = max(d.bounds.minY+30,anchor.maxY+4)
            let h = max(80,d.bounds.minY+offset-top-8)
            let w: CGFloat = 306
            let x = min(d.bounds.maxX-w-4,max(d.bounds.minX+4,anchor.midX-w/2))
            popup = CGRect(x:x,y:top,width:w,height:h)
            evidence = "Показ по нажатию · рамка недоступна (расчёт)"
        }
        guard let panel = popup, let quota = MusicPopupPlacement.quotaBelow(popup:panel,display:d.bounds) else {
            if clickState.armed && clickState.elapsed(Date()) >= 12 {closePopup()}
            else {hideQuota()}
            if !choosingMusic {
                setPopupStatus(clickState.armed ? "Нажатие распознано · окно не подтверждено" : "Музыкальная капсула найдена · откройте плеер")
            }
            return
        }
        let wasHidden = nativePopup == nil
        nativePopup = panel
        if quotaWidth != quota.width {quotaWidth = quota.width}
        if !evidence.isEmpty {setPopupStatus(evidence)}
        if !detail {detail = true} else {place()}
        if wasHidden {checkQuota()}
    }
    func place() {
        guard !paused, quotas, detail, let d = Monitor.current, let popup = nativePopup,
              let r = MusicPopupPlacement.quotaBelow(popup:popup,display:d.bounds) else {tile.orderOut(nil);return}
        let s = d.screen
        let frame = DisplayConversion.appKitRect(r,appKit:s.frame,quartz:d.bounds)
        tile.put(frame)
#if TESTING
        if fixtureMode && !fixtureVisible {
            fixtureVisible = true
            print("FIXTURE_PANEL_VISIBLE \(tile.isVisible) \(Int(frame.width))x\(Int(frame.height))")
            fflush(stdout)
        }
#endif
    }
}
