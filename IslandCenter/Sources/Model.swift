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
    @Published var coordinates = ""
    @Published var failed = false
    @Published var centered = false
    @Published var mode = Mode(rawValue: UserDefaults.standard.string(forKey:"mode") ?? "") ?? .apple {
        didSet {UserDefaults.standard.set(mode.rawValue, forKey:"mode");reset()}
    }
    @Published var quotas = UserDefaults.standard.object(forKey:"showQuota") as? Bool ?? true {
        didSet {
            UserDefaults.standard.set(quotas,forKey:"showQuota")
            if quotas {loadQuota()} else {snapshot = nil; closeQuotaPopup()}
            updatePopupPolling()
            place()
        }
    }
    @Published var reading = false
    @Published var snapshot: CodexQuotaSnapshot?
    @Published var error: String?
    @Published var sampled: Date?
    @Published var detail = false {didSet {place()}}
    @Published var anchorReady = false
    @Published var quotaWidth: CGFloat = 306
    private var musicAnchor: CGRect?
    private var anchorSampled = Date.distantPast
    private var anchorEstimated = true
    private var click = QuotaClick()
    private var popupRect: CGRect?
    private var lastActual = Date.distantPast
    private var actualPopup = false
    private var lastWindows: [CGWindowID:CGRect] = [:]
    private var beforeClick: [CGWindowID:CGRect] = [:]
    private let popupWindows = SystemPopupWindows()
    private var inputTimer: Timer?
    private var priorLeft = false, priorRight = false
    private var nextPopupSample = Date.distantPast
    private var fixtureLogged = false, fixtureVisible = false
    private var fixtureMode: Bool {
#if TESTING
        CommandLine.arguments.contains("--no-ax-popup-fixture-ci")
#else
        false
#endif
    }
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
        // Default to the original 1.3 measurement-only music mode when
        // the current signing identity has no permission. No TCC prompt is
        // needed for its own status-item geometry or mouse button state.
#if TESTING
        if fixtureMode {
            print("NO_AX_TRUST \(ApplePill.allowed())");fflush(stdout)
            trusted = false
            print("NO_AX_PATH trusted=\(trusted) mode=music scan/prompt=forbidden PID=\(ProcessInfo.processInfo.processIdentifier)");fflush(stdout)
            mode = .music
            sampled = Date()
            snapshot = CodexQuotaSnapshot(windows:[CodexWindowQuota(used:25,minutes:300,reset:Date().addingTimeInterval(7200)),CodexWindowQuota(used:60,minutes:10080,reset:Date().addingTimeInterval(259200))],ordinaryUsageAllowed:true)
        }
#endif
        if !trusted && mode == .apple {mode = .music}
        updatePopupPolling()
        let nc = NSWorkspace.shared.notificationCenter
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
        if quotas {loadQuota()}
    }
    @objc func screenNotice(_ note:Notification) {reset()}
    @objc func sleepNotice(_ note:Notification) {paused = true; reset()}
    @objc func wakeNotice(_ note:Notification) {paused = false; reset();checkQuota()}
    func cleanup() {
        epoch += 1
        timer?.invalidate()
        quotaTimer?.invalidate()
        inputTimer?.invalidate()
        NSWorkspace.shared.notificationCenter.removeObserver(self)
        NotificationCenter.default.removeObserver(self)
        balance.clear()
        baseline = nil
        transient = 0
        tile.orderOut(nil)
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
        guard quotas, !paused, !reading, !fixtureMode else {return}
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
              let n = Double(gapEntry.replacingOccurrences(of:",",with:".")),n.isFinite else {return}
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
#if TESTING
        if fixtureMode {print("NO_AX_STEP x=\(x) estimated=\(estimated) delta=\(delta) own=\(balance.geometry)");fflush(stdout)}
#endif
        let stats = String(format: "Расчётное X  %.1f     ·     Центр  %.1f",estimated,center)
        if coordinates != stats {coordinates = stats}
        if abs(delta) <= 0.51 {
            calibrationTries = 0
            status("Отступ рассчитан для одной музыкальной капсулы шириной 59 пт. Проверьте положение визуально.")
            updateEstimatedAnchor(display,centerX:estimated)
            return
        }
        clearAnchor()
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
        if let display = Monitor.current, let x = balance.leftEdge {
            updateEstimatedAnchor(display,centerX:x-37.5-(av ? 62 : 0))
        }
        let spans = balance.geometry
        let stats = spans.isEmpty ? "" : "Границы отступа  " + spans
        if coordinates != stats {coordinates = stats}
        nextSample = Date().addingTimeInterval(1)
        if measuring, trusted, let display = Monitor.current,
           let pid = NSRunningApplication.runningApplications(withBundleIdentifier:ApplePill.owner).first?.processIdentifier {
            let token = epoch
            reader.sample(pid:pid,bounds:display.bounds) { [weak self] report in
                guard let self, self.epoch == token else {return}
                let msg = (report?.trace ?? "Нет данных") + (report?.group.map {String(format:" · X %.1f",$0.midX)} ?? "")
                if self.debugText != msg {self.debugText = msg}
                if let r = report, let rect = r.group {
                    self.status(String(format:"Центр активности  %.1f   ·   Экран  %.1f",rect.midX,display.bounds.midX))
                }
            }
        }
    }
    func promptAccess() {
        if !ApplePill.allowed(prompt:true), let u = URL(string:"x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility") { NSWorkspace.shared.open(u) }
    }

    func reset() {
        epoch += 1
        clearAnchor()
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
        if mode == .size, !paused { applyWidth() }
        place()
    }
    private func fail(_ reason:String) {
        epoch += 1
        clearAnchor()
        balance.clear()
        baseline = nil
        transient = 0
        adjust = Alignment()
        failed = true
        retry = Date().addingTimeInterval(20)
        status(reason)
    }
    private func tick() {
        guard !paused, Date() >= nextSample, mode != .off else {return}
        if mode == .music {if let d = Monitor.current {estimate(d)};return}
        let approved = ApplePill.allowed()
        if trusted != approved {trusted = approved;reset();return}
        if mode == .size {manualTick();return}
        guard approved else {
            status("Нужен доступ к положению значков в строке меню.")
            nextSample = Date().addingTimeInterval(1)
            return
        }
        if failed {if Date() >= retry && text.hasPrefix("При проверке изменилось") {reset()};return}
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
        let msg = (report?.trace ?? "Нет ответа MenuBarAgent") + (report.map { r in
            " · Значки " + r.neighbors.map { String(format:"%.1f", $0.box.midX) }.joined(separator:" ")
        } ?? "")
        if debugText != msg {debugText = msg}
        if report?.denied == true {
            if grewGap || adjust.locked {reset()}
            status("MenuBarAgent не вернул координаты. Можно выбрать «По музыке» без чтения строки меню.")
            nextSample = Date().addingTimeInterval(2)
            return
        }
        guard let report, let rect = report.group else {
            missing += 1
            if missing < 3 {return}
            if grewGap && !adjust.locked {
                fail("При сдвиге активность исчезла. Убрал отступ. Освободите место в строке меню и повторите проверку.")
                return
            }
            grewGap = false
            clearAnchor()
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
            clearAnchor()
            balance.change(to:v)
            status("Проверяю смещение. До центра \(Int(abs(delta).rounded())) пт.")
            nextSample = Date().addingTimeInterval(0.52)
        case .wait: break
        case .centered:
            grewGap = false
            baseline = nil
            status(String(format: "Активности Apple по центру. Отклонение %.1f пт.",abs(delta)),ok:true)
            if let music = report.musicAnchor {updateAnchor(music,display:d,estimated:false)}
            nextSample = Date().addingTimeInterval(0.77)
        case .unsupported:
            fail("macOS не сдвинула Live Activities на нужное расстояние. Отступ убран.")
        }
    }
    private func updateEstimatedAnchor(_ d:Monitor, centerX:CGFloat) {
        let band = d.screen.frame.maxY-d.screen.visibleFrame.maxY
        guard let r = QuotaAnchor.estimated(centerX:centerX,appKitScreen:d.screen.frame,quartzScreen:d.bounds,menuHeight:band) else {
            clearAnchor();return
        }
        updateAnchor(r,display:d,estimated:true)
    }
    private func updateAnchor(_ r:CGRect,display:Monitor,estimated:Bool) {
        guard r.width >= 20, r.width<=240, r.height>=12, r.height<=40,
              display.bounds.contains(r) else {clearAnchor();return}
        musicAnchor = r
        anchorSampled = Date()
        anchorEstimated = estimated
        if !anchorReady {anchorReady = true}
        if !click.armed && !fixtureMode {
            lastWindows = popupWindows.snapshot(anchor:r,display:display.bounds)
        }
#if TESTING
        if fixtureMode && !fixtureLogged {
            fixtureLogged = true
            print("NO_AX_CALIBRATED center=\(r.midX) ownSpacer=\(balance.geometry)")
            print("FIXTURE_ANCHOR \(r.midX) \(r.midY)")
            fflush(stdout)
        }
#endif
    }
    private func clearAnchor() {
        musicAnchor = nil
        if anchorReady {anchorReady = false}
        closeQuotaPopup()
    }
    private func closeQuotaPopup() {
        click.close()
        popupRect = nil
        actualPopup = false
        lastActual = .distantPast
        beforeClick.removeAll()
        if detail {detail = false}
        tile.orderOut(nil)
#if TESTING
        if fixtureMode && fixtureVisible {fixtureVisible = false;print("FIXTURE_PANEL_HIDDEN \(tile.isVisible)");fflush(stdout)}
#endif
    }
    private func updatePopupPolling() {
        inputTimer?.invalidate();inputTimer = nil
        guard quotas else {return}
        priorLeft = CGEventSource.buttonState(.combinedSessionState,button:.left)
        priorRight = CGEventSource.buttonState(.combinedSessionState,button:.right)
        let timer = Timer(timeInterval:0.025,repeats:true) { [weak self] _ in
            Task { @MainActor in self?.pollPopupInput() }
        }
        timer.tolerance = 0.004
        RunLoop.main.add(timer,forMode:.common)
        inputTimer = timer
    }
    private func pollPopupInput() {
        guard !paused, quotas, let d = Monitor.current else {return}
        // No AX/event-tap/keyboard access. Only the current public button
        // state and local pointer, used for the measured capsule and dismissal.
        let left = CGEventSource.buttonState(.combinedSessionState,button:.left)
        let right = CGEventSource.buttonState(.combinedSessionState,button:.right)
        let newLeft = left && !priorLeft, newRight = right && !priorRight
        priorLeft = left;priorRight = right
        if newLeft || newRight {
            let q = CGEvent(source:nil)?.location ??
                DisplayConversion.quartzPoint(NSEvent.mouseLocation,appKit:d.screen.frame,quartz:d.bounds)
            let inside = newLeft && Date().timeIntervalSince(anchorSampled)<3 &&
                musicAnchor?.insetBy(dx:-1,dy:-1).contains(q) == true
            if inside {
                if click.armed {closeQuotaPopup()}
                else {
                    click.begin(Date())
                    beforeClick = lastWindows
                    nextPopupSample = Date().addingTimeInterval(0.20)
#if TESTING
                    if fixtureMode {print("FIXTURE_CLICK CGEventSource");fflush(stdout)}
#endif
                }
            } else if click.armed {
                let inPanel = popupRect.map { r in
                    r.contains(q) || MusicPopupPlacement.quotaBelow(popup:r,display:d.bounds)?.contains(q) == true
                } ?? false
                if !inPanel {closeQuotaPopup()}
            }
        }
        if click.armed && Date() >= nextPopupSample {
            nextPopupSample = Date().addingTimeInterval(0.25)
            updatePopup(d)
        }
    }
    private func updatePopup(_ d:Monitor) {
        guard let anchor = musicAnchor else {closeQuotaPopup();return}
        let current = fixtureMode ? [:] : popupWindows.snapshot(anchor:anchor,display:d.bounds)
        let changed = current.filter { key,rect in beforeClick[key].map { $0 != rect } ?? true }
        let actual = MusicPopupPlacement.select(pill:anchor,candidates:Array(changed.values),display:d.bounds)
        if let r = actual {
            popupRect = r
            actualPopup = true
            lastActual = Date()
        } else if actualPopup {
            if Date().timeIntervalSince(lastActual)>0.8 {closeQuotaPopup();return}
        } else if click.elapsed(Date()) >= 0.20 && click.elapsed(Date()) < 12 {
            // User clicked the measured music location; when the system
            // hides its popup geometry, use the known panel-sized estimate.
            popupRect = QuotaAnchor.estimatedPopup(anchor:anchor,display:d.bounds)
        } else if click.elapsed(Date()) >= 12 {
            closeQuotaPopup();return
        }
        guard let r = popupRect, let quota = MusicPopupPlacement.quotaBelow(popup:r,display:d.bounds) else {return}
        if quotaWidth != quota.width {quotaWidth = quota.width}
        if !detail {detail = true} else {place()}
    }
    func place() {
        guard !paused, quotas, detail, let d = Monitor.current, let popup = popupRect,
              let r = MusicPopupPlacement.quotaBelow(popup:popup,display:d.bounds) else {tile.orderOut(nil);return}
        let frame = DisplayConversion.appKitRect(r,appKit:d.screen.frame,quartz:d.bounds)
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
