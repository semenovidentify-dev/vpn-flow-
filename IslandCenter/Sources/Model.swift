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
            if quotas {loadQuota()} else {snapshot = nil; hideQuota()}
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
        tile.appearance = NSAppearance(named:.darkAqua)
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
        NSWorkspace.shared.notificationCenter.removeObserver(self)
        NotificationCenter.default.removeObserver(self)
        balance.clear()
        baseline = nil
        transient = 0
        tile.orderOut(nil)
    }
    func hideQuota() {
        nativePopup = nil
        if detail {detail = false}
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
        guard quotas, !paused, !reading else {return}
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
    func promptAccess() {
        if !ApplePill.allowed(prompt:true), let u = URL(string:"x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility") { NSWorkspace.shared.open(u) }
    }

    func reset() {
        epoch += 1
        hideQuota()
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
        hideQuota()
        balance.clear()
        baseline = nil
        transient = 0
        adjust = Alignment()
        failed = true
        retry = Date().addingTimeInterval(20)
        status(reason)
    }
    private func tick() {
        guard !paused, Date() >= nextSample else {return}
        if mode == .music || mode == .off {
            guard let d = Monitor.current else {hideQuota();return}
            if mode == .music && nativePopup == nil {estimate(d)} else {nextSample = Date().addingTimeInterval(0.35)}
            if quotas, ApplePill.allowed(), let pid = NSRunningApplication.runningApplications(withBundleIdentifier:ApplePill.owner).first?.processIdentifier {
                let token = epoch
                reader.sample(pid:pid,bounds:d.bounds) { [weak self] result in
                    guard let self, self.epoch == token else {return}
                    self.observePopup(result,d)
                }
            } else {hideQuota()}
            return
        }
        let approved = ApplePill.allowed()
        if trusted != approved {trusted = approved;reset();return}
        if mode == .size {if !approved {hideQuota()};manualTick();return}
        guard approved else {
            hideQuota()
            status("Нужен доступ к положению значков в строке меню.")
            nextSample = Date().addingTimeInterval(1)
            return
        }
        if failed {if Date() >= retry && text.hasPrefix("При проверке изменилось") {reset()};hideQuota();return}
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
        if quotas && report.musicPopup != nil {nextSample = Date().addingTimeInterval(0.35);return}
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
    private func observePopup(_ report: MenuSample?, _ d: Monitor) {
        guard quotas, let r = report, let popup = r.musicPopup,
              MusicPopupPlacement.quotaBelow(popup:popup,display:d.bounds) != nil else {
            if popupStatus != "Откройте системный плеер Apple" {popupStatus = "Откройте системный плеер Apple"}
            hideQuota()
            return
        }
        let wasHidden = nativePopup == nil
        nativePopup = popup
        let width = MusicPopupPlacement.quotaBelow(popup:popup,display:d.bounds)?.width ?? 294
        if quotaWidth != width {quotaWidth = width}
        if popupStatus != r.popupEvidence {popupStatus = r.popupEvidence}
        if !detail {detail = true} else {place()}
        if wasHidden {checkQuota()}
    }
    func place() {
        guard !paused, quotas, detail, let d = Monitor.current, let popup = nativePopup,
              let r = MusicPopupPlacement.quotaBelow(popup:popup,display:d.bounds) else {tile.orderOut(nil);return}
        let s = d.screen
        let frame = CGRect(x:s.frame.minX+r.minX-d.bounds.minX,
                           y:s.frame.maxY-(r.maxY-d.bounds.minY),
                           width:r.width,height:r.height)
        tile.put(frame)
    }
}
