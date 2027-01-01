import AppKit
import SwiftUI
import Foundation
import Darwin
import Combine
import QuartzCore

struct BridgeStatus: Codable, Equatable {
    let title: String
    let detail: String?
    let kind: String?
}
enum IslandPlacement: String, CaseIterable {
    case topLeft, topCenter, topRight, bottomLeft, bottomCenter, bottomRight
    var title: String {
        switch self {
        case .topLeft: return "Слева сверху"
        case .topCenter: return "По центру сверху"
        case .topRight: return "Справа сверху"
        case .bottomLeft: return "Слева снизу"
        case .bottomCenter: return "По центру снизу"
        case .bottomRight: return "Справа снизу"
        }
    }
    var bottom: Bool { [.bottomLeft,.bottomCenter,.bottomRight].contains(self) }
    var alignment: Alignment {
        switch self {
        case .topLeft: return .topLeading
        case .topCenter: return .top
        case .topRight: return .topTrailing
        case .bottomLeft: return .bottomLeading
        case .bottomCenter: return .bottom
        case .bottomRight: return .bottomTrailing
        }
    }
}
struct IslandLayout: Equatable {
    let compact: CGSize
    let expanded: CGSize
    static let standard = IslandLayout(compact: CGSize(width: 208, height: 36), expanded: CGSize(width: 360, height: 216))
    static func forVisibleFrame(_ visible: CGRect) -> IslandLayout {
        func fit(_ size: CGSize) -> CGSize {
            CGSize(width: min(size.width, max(1, visible.width - 16)),
                   height: min(size.height, max(1, visible.height - 14)))
        }
        return IslandLayout(compact: fit(standard.compact), expanded: fit(standard.expanded))
    }
    func frame(in visible: CGRect, expanded: Bool, placement: IslandPlacement = .topCenter) -> CGRect {
        let size = expanded ? self.expanded : compact
        let x: CGFloat
        switch placement {
        case .topLeft, .bottomLeft: x = visible.minX + 8
        case .topRight, .bottomRight: x = visible.maxX - size.width - 8
        default: x = visible.midX - size.width / 2
        }
        let y = placement.bottom ? visible.minY + 7 : visible.maxY - size.height
        return CGRect(x:x,y:y,width:size.width,height:size.height)
    }
}
final class IslandModel: ObservableObject {
    @Published private(set) var expanded = false
    @Published private(set) var displayedExpanded = false
    @Published private(set) var contentVisible = true
    @Published var remaining: Int = 0
    @Published var running = false
    @Published private(set) var paused = false
    @Published private(set) var bridge: BridgeStatus?
    @Published private(set) var hoverExpansion: Bool
    @Published private(set) var layout = IslandLayout.standard
    @Published private(set) var placement = IslandPlacement(rawValue: UserDefaults.standard.string(forKey: "IslandFlow.placement") ?? "") ?? .topCenter
    func setPlacement(_ value: IslandPlacement) {
        placement = value
        UserDefaults.standard.set(value.rawValue, forKey: "IslandFlow.placement")
    }
    let music = MediaHub()
    private var deadline: Date?
    private var ticker: Timer?
    private var hoverCollapse: DispatchWorkItem?
    private var hoverOpen: DispatchWorkItem?
    var onResize: ((Bool) -> Void)?
    private var watch: DispatchSourceFileSystemObject?
    private let folder = FileManager.default.homeDirectoryForCurrentUser
        .appendingPathComponent("Library/Application Support/IslandFlow", isDirectory: true)

    private static let hoverPreference = "IslandFlow.hoverExpansion"
    init(hoverExpansion: Bool? = nil) {
        self.hoverExpansion = hoverExpansion ?? UserDefaults.standard.bool(forKey: Self.hoverPreference)
    }
    func toggleHoverExpansion() {
        hoverExpansion.toggle()
        UserDefaults.standard.set(hoverExpansion, forKey: Self.hoverPreference)
        hoverOpen?.cancel(); hoverOpen = nil
    }
    func setLayout(_ value: IslandLayout) { if layout != value { layout = value } }
    func pointerEntered(_ inside: Bool) {
        hoverCollapse?.cancel(); hoverCollapse = nil
        hoverOpen?.cancel(); hoverOpen = nil
        if inside {
            // Mac activity details open on click by default; optional hover requires a deliberate dwell.
            if hoverExpansion && !expanded {
                let work = DispatchWorkItem { [weak self] in self?.setExpanded(true) }
                hoverOpen = work
                DispatchQueue.main.asyncAfter(deadline: .now() + .milliseconds(160), execute: work)
            }
            return
        }
        guard expanded && hoverExpansion else { return }
        let work = DispatchWorkItem { [weak self] in self?.setExpanded(false) }
        hoverCollapse = work
        DispatchQueue.main.asyncAfter(deadline: .now() + .milliseconds(180), execute: work)
    }
    func setExpanded(_ value: Bool) {
        hoverCollapse?.cancel(); hoverCollapse = nil
        hoverOpen?.cancel(); hoverOpen = nil
        guard expanded != value else { return }
        let reduced = NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
        if reduced { expanded = value }
        else { withAnimation(.easeInOut(duration: 0.24)) { expanded = value } }
        music.setExpanded(value)
        onResize?(value)
    }
    func presentContent(_ expanded: Bool, visible: Bool) {
        displayedExpanded = expanded; contentVisible = visible
    }
    func fadeContent(_ visible: Bool, duration: Double) {
        if NSWorkspace.shared.accessibilityDisplayShouldReduceMotion || duration == 0 { contentVisible = visible }
        else { withAnimation(.easeInOut(duration: duration)) { contentVisible = visible } }
    }
    func start(_ seconds: Int) {
        guard seconds > 0 else { return }
        ticker?.invalidate()
        paused = false; remaining = seconds; deadline = Date().addingTimeInterval(Double(seconds)); running = true
        let next = Timer(timeInterval: 1, repeats: true) { [weak self] _ in self?.tick() }
        next.tolerance = 0.08; ticker = next
        RunLoop.main.add(next, forMode: .common)
    }
    private func tick() {
        guard let deadline else { return }
        let seconds = max(0, Int(ceil(deadline.timeIntervalSinceNow)))
        if remaining != seconds { remaining = seconds }
        if seconds == 0 { stop(); NSSound.beep() }
    }
    func toggleTimer() {
        guard running else {return}
        if paused { start(remaining) }
        else {
            tick()
            guard running else {return}
            ticker?.invalidate(); ticker=nil; deadline=nil; paused=true
        }
    }
    func stop() { paused = false; ticker?.invalidate(); ticker = nil; deadline = nil; running = false; remaining = 0 }
    var timeText: String { String(format: "%02d:%02d", remaining / 60, remaining % 60) }
    func startBridge() {
        do { try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true) } catch { return }
        // A status file from an earlier login is not evidence of a current session.
        // Wait for a new atomic write from Home Flow.
        let fd = open(folder.path, O_EVTONLY)
        guard fd >= 0 else { return }
        let source = DispatchSource.makeFileSystemObjectSource(fileDescriptor: fd, eventMask: [.write, .rename, .delete], queue: .main)
        source.setEventHandler { [weak self] in self?.readBridge() }
        source.setCancelHandler { close(fd) }
        watch = source; source.resume()
    }
    private let bridgeStart=Date()
    private func readBridge() {
        let url = folder.appendingPathComponent("status.json")
        guard let attributes=try? url.resourceValues(forKeys:[.fileSizeKey,.contentModificationDateKey,.isRegularFileKey,.isSymbolicLinkKey]),
              attributes.isRegularFile==true,attributes.isSymbolicLink != true,
              let modified=attributes.contentModificationDate,modified>=bridgeStart,
              let size=attributes.fileSize,
              size <= 16384, let data = try? Data(contentsOf: url),
              let value = try? JSONDecoder().decode(BridgeStatus.self, from: data),
              !value.title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { if bridge != nil { bridge = nil }; return }
        if bridge != value { bridge = value }
    }
    deinit { ticker?.invalidate(); hoverCollapse?.cancel(); hoverOpen?.cancel(); watch?.cancel() }
}
// A restrained hover response, with the entire visible surface clickable.
private struct HoverSurface: ViewModifier {
    let radius: CGFloat
    @State private var hovering = false
    @Environment(\.isEnabled) private var enabled
    func body(content: Content) -> some View {
        content
            .background((hovering && enabled ? Color.white.opacity(0.13) : Color.white.opacity(0.075)),
                        in: RoundedRectangle(cornerRadius: radius, style: .continuous))
            .contentShape(RoundedRectangle(cornerRadius: radius, style: .continuous))
            .onHover { hovering = $0 }
    }
}
private struct IslandGlass: NSViewRepresentable {
    func makeNSView(context: Context) -> NSVisualEffectView {
        let view = NSVisualEffectView()
        view.material = .hudWindow
        view.blendingMode = .behindWindow
        view.state = .active
        view.appearance = NSAppearance(named: .darkAqua)
        return view
    }
    func updateNSView(_ view: NSVisualEffectView, context: Context) {}
}
struct IslandView: View {
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency
    @ObservedObject var model: IslandModel
    @ObservedObject var music: MediaHub
    let onCollapse: () -> Void
    let onMusicSettings: () -> Void
    private var accent: Color { Color(red: 0.51, green: 0.78, blue: 1) }
    private var muted: Color { .white.opacity(0.70) }
    var body: some View {
        GeometryReader { geo in
            ZStack(alignment: model.placement.alignment) {
                if model.displayedExpanded {
                    largePanel.frame(width: model.layout.expanded.width, height: model.layout.expanded.height)
                } else {
                    smallPanel.frame(width: model.layout.compact.width, height: model.layout.compact.height)
                }
            }
            .frame(width: geo.size.width, height: geo.size.height, alignment: model.placement.alignment)
            .opacity(model.contentVisible ? 1 : 0)
            .allowsHitTesting(model.contentVisible)
        }
        .background {
            if reduceTransparency { Color(red: 0.075, green: 0.085, blue: 0.10) }
            else {
                IslandGlass()
                    .overlay(Color(red: 0.035, green: 0.045, blue: 0.065).opacity(0.42))
                    .overlay(LinearGradient(colors:[.white.opacity(0.09),.clear],startPoint:.topLeading,endPoint:.bottomTrailing))
            }
        }
        .clipShape(RoundedRectangle(cornerRadius: model.expanded ? 28 : 20, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: model.expanded ? 28 : 20, style: .continuous).strokeBorder(.white.opacity(0.19), lineWidth: 0.8).allowsHitTesting(false))
        .foregroundStyle(.white)
        .contentShape(RoundedRectangle(cornerRadius: model.expanded ? 28 : 20, style: .continuous))
        .onHover { inside in model.pointerEntered(inside) }
        .onTapGesture { if !model.expanded { model.setExpanded(true) } }
        .preferredColorScheme(.dark)
    }
    private var hasTrack: Bool { music.trackTitle != nil }
    private var timerColor: Color { Color(red: 1, green: 0.67, blue: 0.24) }

    @ViewBuilder private func artwork(_ side: CGFloat) -> some View {
        let shape=RoundedRectangle(cornerRadius: side * 0.23, style: .continuous)
        if hasTrack, let art=music.artwork {
            Image(nsImage: art).resizable().scaledToFill()
                .frame(width:side,height:side).clipShape(shape)
                .overlay(shape.strokeBorder(.white.opacity(0.13),lineWidth:0.6))
                .accessibilityHidden(true)
        } else {
            Image(systemName: model.running && !hasTrack ? "timer" : "music.note")
                .font(.system(size:side * 0.44,weight:.medium))
                .foregroundStyle(model.running && !hasTrack ? timerColor : accent)
                .frame(width:side,height:side)
                .background(.white.opacity(0.09),in:shape).accessibilityHidden(true)
        }
    }

    var smallPanel: some View {
        HStack(spacing: 8) {
            artwork(24)
            if model.running {
                Text(model.timeText).font(.system(size:14, weight:.semibold,design:.rounded))
                    .monospacedDigit().foregroundStyle(timerColor)
                    .accessibilityLabel("Таймер " + model.timeText)
                Spacer(minLength:0)
                Image(systemName:model.paused ? "pause.fill" : "timer").foregroundStyle(timerColor)
            } else {
                Text(music.trackTitle ?? model.bridge?.title ?? "")
                    .font(.system(size:13,weight:.medium)).lineLimit(1).truncationMode(.tail)
                Spacer(minLength:0)
                Image(systemName: hasTrack ? "waveform" : "chevron.down")
                    .foregroundStyle(hasTrack ? accent : muted).accessibilityHidden(true)
            }
        }
        .padding(.leading,7).padding(.trailing,14)
        .accessibilityElement(children:.combine).accessibilityAddTraits(.isButton)
        .accessibilityHint("Нажми, чтобы раскрыть")
        .accessibilityAction { model.setExpanded(true) }
    }
    private func roundButton(_ icon:String, _ label:String, _ action:@escaping ()->Void) -> some View {
        Button(action:action) {
            Image(systemName:icon).font(.system(size:14,weight:.semibold))
                .foregroundStyle(muted).frame(width:32,height:32).modifier(HoverSurface(radius:16))
        }.buttonStyle(.plain).accessibilityLabel(label)
    }
    var largePanel: some View {
        VStack(spacing:10) {
            HStack(spacing:10) {
                artwork(48)
                VStack(alignment:.leading,spacing:4) {
                    Text(music.trackTitle ?? model.bridge?.title ?? music.source.name)
                        .font(.system(size:15,weight:.semibold)).lineLimit(1)
                    Text(hasTrack ? ((music.artist?.isEmpty == false ? music.artist : nil) ?? music.source.name) : (model.bridge?.detail ?? music.message))
                        .font(.system(size:12.5)).foregroundStyle(muted).lineLimit(1)
                }.frame(maxWidth:.infinity,alignment:.leading)
                roundButton("gearshape","Выбрать источник музыки",onMusicSettings)
                roundButton("chevron.up","Свернуть островок",onCollapse)
            }.frame(height:48)
            Group {
                if hasTrack, music.progressFraction != nil, let state=music.status?.state,
                   let position=state.progress, let duration=state.duration {
                    PlaybackProgress(position:position,duration:duration,playing:music.playing,sampledAt:music.sampledAt)
                } else if hasTrack {
                    Text(music.source.name).font(.caption).foregroundStyle(muted).lineLimit(1)
                } else {
                    Color.clear.accessibilityHidden(true)
                }
            }.frame(height:18)
            Group {
                if hasTrack && MusicAction.allCases.contains(where:music.supports) {
                    HStack(spacing:16) {
                        musicButton(.previous, icon:"backward.fill", label:"Предыдущий")
                        musicButton(.toggle, icon:music.playing ? "pause.fill" : "play.fill",
                                    label:music.playing ? "Пауза" : "Воспроизвести")
                        musicButton(.next, icon:"forward.fill", label:"Следующий")
                    }.frame(maxWidth:.infinity)
                    .overlay(alignment:.trailing) {
                        if music.pending {
                            Image(systemName:"ellipsis").foregroundStyle(muted).accessibilityLabel("Выполняется команда")
                        } else if music.message.hasPrefix("Нет ") || music.message.hasPrefix("Плеер отклонил") {
                            Image(systemName:"exclamationmark.circle").foregroundStyle(.orange).accessibilityLabel(music.message)
                        }
                    }
                } else if hasTrack {
                    Label("Только информация",systemImage:"info.circle").foregroundStyle(muted).font(.callout)
                } else {
                    Button(action:onMusicSettings) {
                        Text("Выбрать источник музыки").font(.system(size:13,weight:.medium))
                            .frame(maxWidth:.infinity,minHeight:38).modifier(HoverSurface(radius:19))
                    }.buttonStyle(.plain).accessibilityHint("Подключить плеер с разрешения владельца")
                }
            }.frame(height:44)
            Rectangle().fill(.white.opacity(0.12)).frame(height:1)
            HStack(spacing:8) {
                Image(systemName:"timer").foregroundStyle(timerColor).font(.system(size:16,weight:.medium)).frame(width:26)
                    .accessibilityLabel("Таймер")
                if model.running {
                    Text(model.timeText).monospacedDigit().font(.system(size:18,weight:.medium,design:.rounded))
                        .foregroundStyle(timerColor).accessibilityLabel("Осталось " + model.timeText)
                    Spacer()
                    roundButton(model.paused ? "play.fill":"pause.fill", model.paused ? "Продолжить таймер":"Приостановить таймер") {model.toggleTimer()}
                    roundButton("stop.fill","Остановить таймер") {model.stop()}
                } else {
                    ForEach([1,5,15],id:\.self) { minute in
                        Button(action:{model.start(minute*60)}) {
                            Text("\(minute) мин").font(.system(size:13,weight:.medium)).lineLimit(1)
                                .frame(maxWidth:.infinity,minHeight:32).modifier(HoverSurface(radius:16))
                        }.buttonStyle(.plain).accessibilityLabel("Таймер на \(minute) мин")
                    }
                }
            }.frame(height:37)
        }.padding(.horizontal,16).padding(.vertical,14)
    }
    private func musicButton(_ action: MusicAction, icon:String, label:String) -> some View {
        let central=action == .toggle
        return Button(action:{music.send(action)}) {
            Image(systemName:icon).font(.system(size:central ? 19 : 17,weight:.semibold))
                .foregroundStyle(central ? Color.black : Color.white)
                .frame(width:44,height:44)
                .background(central ? Color.white : Color.clear,in:Circle())
                .contentShape(Circle())
        }
        .buttonStyle(.plain).disabled(!music.canControl(action))
        .opacity(!music.supports(action) ? 0 : (music.canControl(action) || music.pending ? 1 : 0.4))
        .accessibilityHidden(!music.supports(action)).accessibilityLabel(label)
    }
}

// One small timeline only while detail is visible and audio is playing.
// No display link, progress poll, or timer in the compact presentation.
private struct PlaybackProgress: View {
    let position:Double
    let duration:Double
    let playing:Bool
    let sampledAt:Date
    private func stamp(_ value:Double)->String {
        let s=Int(min(359999,max(0,value)))
        return s<3600 ? String(format:"%d:%02d",s/60,s%60) : String(format:"%d:%02d:%02d",s/3600,(s/60)%60,s%60)
    }
    var body: some View {
        if playing {
            TimelineView(.periodic(from:sampledAt,by:1)) { context in
                bar(min(duration,position+max(0,context.date.timeIntervalSince(sampledAt))))
            }
        } else { bar(min(duration,position)) }
    }
    private func bar(_ elapsed:Double)->some View {
        HStack(spacing:9) {
            Text(stamp(elapsed))
            GeometryReader { geo in
                Capsule().fill(.white.opacity(0.17)).overlay(alignment:.leading) {
                    Capsule().fill(.white.opacity(0.85)).frame(width:geo.size.width*min(1,max(0,elapsed/duration)))
                }
            }.frame(height:4)
            Text("−"+stamp(duration-elapsed))
        }.font(.system(size:11,weight:.medium)).monospacedDigit().foregroundStyle(.white.opacity(0.7))
            .accessibilityElement(children:.ignore).accessibilityLabel("Ход воспроизведения")
            .accessibilityValue(stamp(elapsed)+" из "+stamp(duration))
    }
}

struct UpwardSwipe {
    private var x:CGFloat=0, y:CGFloat=0
    private var tracking=false
    mutating func feed(dx:CGFloat,dy:CGFloat,phase:NSEvent.Phase)->Bool {
        if phase.contains(.began) {x=0;y=0;tracking=true}
        if phase.contains(.ended) || phase.contains(.cancelled) {tracking=false}
        guard tracking else{return false}
        x += abs(dx);y += dy
        if x>22 || y < -12 {tracking=false}
        if tracking && y>=42 {tracking=false;return true}
        return false
    }
}
final class IslandPanel: NSPanel {
    var collapse:(()->Void)?
    var context:((NSEvent)->Void)?
    private var swipe=UpwardSwipe()
    override func sendEvent(_ event:NSEvent) {
        if event.type == .rightMouseDown || (event.type == .leftMouseDown && event.modifierFlags.contains(.control)) {
            context?(event);return
        }
        if event.type == .scrollWheel && event.hasPreciseScrollingDeltas && event.momentumPhase.isEmpty {
            if swipe.feed(dx:event.scrollingDeltaX,dy:event.scrollingDeltaY * (event.isDirectionInvertedFromDevice ? 1 : -1),phase:event.phase) {
                collapse?();return
            }
        }
        super.sendEvent(event)
    }
    override var canBecomeKey: Bool { false }
    override var canBecomeMain: Bool { false }
}
final class AppDelegate: NSObject, NSApplicationDelegate {
    private let model = IslandModel()
    private var panel: IslandPanel!
    private var menuItem: NSStatusItem!
    private var actionMenu: NSMenu!
    private var hoverMenuItem: NSMenuItem!
    private var placementMenu: NSMenu!
    private var screenObserver: NSObjectProtocol?
    private var activityCancellable: AnyCancellable?
    private var hasActivity = false
    private var userSuppressed = UserDefaults.standard.bool(forKey: "IslandFlow.activityHidden")
    private var visibilityEpoch = 0
    private var resizeEpoch = 0
    private var dismissing = false
    private var workspaceObservers: [NSObjectProtocol] = []
    private var sleepReasons = Set<String>()
    func applicationDidFinishLaunching(_ notification: Notification) {
        panel = IslandPanel(contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        panel.isOpaque = false; panel.backgroundColor = .clear; panel.hasShadow = false
        panel.level = .floating; panel.hidesOnDeactivate = false; panel.isMovable = false
        panel.collectionBehavior = [.canJoinAllSpaces, .stationary]
        panel.isReleasedWhenClosed = false
        panel.collapse = { [weak self] in self?.model.setExpanded(false) }
        panel.context = { [weak self] event in
            guard let self,let view=self.panel.contentView else{return}
            self.updateMenuState()
            NSMenu.popUpContextMenu(self.actionMenu,with:event,for:view)
        }
        panel.contentView = NSHostingView(rootView: IslandView(model: model, music: model.music, onCollapse: { [weak self] in self?.model.setExpanded(false) }, onMusicSettings: { [weak self] in self?.chooseMediaSource() }))
        model.onResize = { [weak self] expanded in self?.resizeForState(expanded) }
        menuItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        if let button = menuItem.button {
            button.image = NSImage(systemSymbolName: "capsule.fill", accessibilityDescription: "Island Flow")
            button.image?.isTemplate = true
            button.toolTip = "Island Flow • Нажми для подробностей, правый клик — меню"
            button.target = self; button.action = #selector(statusClicked(_:))
            button.sendAction(on: [.leftMouseUp, .rightMouseUp])
        }
        actionMenu = NSMenu()
        let show = NSMenuItem(title: "Показать Island Flow", action: #selector(showDetails), keyEquivalent: "")
        show.target = self; actionMenu.addItem(show)
        let hide = NSMenuItem(title: "Скрыть и приостановить опрос", action: #selector(hideActivity), keyEquivalent: "")
        hide.target = self; actionMenu.addItem(hide)
        hoverMenuItem = NSMenuItem(title: "Раскрывать при наведении", action: #selector(toggleHover), keyEquivalent: "")
        hoverMenuItem.target = self; actionMenu.addItem(hoverMenuItem)
        let location = NSMenuItem(title: "Положение на экране", action: nil, keyEquivalent: "")
        placementMenu = NSMenu()
        for placement in IslandPlacement.allCases {
            let item = NSMenuItem(title:placement.title, action:#selector(changePlacement(_:)), keyEquivalent:"")
            item.target = self; item.representedObject = placement.rawValue; placementMenu.addItem(item)
        }
        location.submenu = placementMenu; actionMenu.addItem(location); actionMenu.addItem(.separator())
        let configure = NSMenuItem(title: "Источник музыки…", action: #selector(chooseMediaSource), keyEquivalent: "")
        configure.target = self; actionMenu.addItem(configure)
        let disconnect = NSMenuItem(title: "Music Flow: отключить", action: #selector(disconnectMusic), keyEquivalent: "")
        disconnect.target = self; actionMenu.addItem(disconnect)
        let chrome = NSMenuItem(title: "Chrome: отключить связь", action: #selector(disconnectChrome), keyEquivalent: "")
        chrome.target=self;actionMenu.addItem(chrome);actionMenu.addItem(.separator())
        let quit = NSMenuItem(title: "Выйти", action: #selector(quitApp), keyEquivalent: "q")
        quit.target = self; actionMenu.addItem(quit)
        activityCancellable = Publishers.CombineLatest3(model.$running, model.$bridge, model.music.$status)
            .map { running, bridge, music in
                running || bridge != nil || (music?.online == true && music?.state?.playing == true)
            }.removeDuplicates().receive(on: DispatchQueue.main)
            .sink { [weak self] active in self?.activityChanged(active) }
        model.startBridge()
        model.music.restore()
        // The menu-bar anchor is visible; a configured idle endpoint can be checked slowly.
        // Explicit Hide suspends all requests. No floating panel at rest without an activity.
        model.music.setVisible(!userSuppressed)
        position(false, animated: false)
        observeSleep()
        screenObserver = NotificationCenter.default.addObserver(forName: NSApplication.didChangeScreenParametersNotification, object: nil, queue: .main) { [weak self] _ in
            guard let self else { return }; self.resizeEpoch += 1; self.model.presentContent(self.model.expanded, visible: true); self.position(self.model.expanded, animated: false)
        }
    }
    private func observeSleep() {
        let center = NSWorkspace.shared.notificationCenter
        for (name, reason, asleep) in [(NSWorkspace.willSleepNotification, "system", true),
                                      (NSWorkspace.didWakeNotification, "system", false),
                                      (NSWorkspace.screensDidSleepNotification, "screen", true),
                                      (NSWorkspace.screensDidWakeNotification, "screen", false)] {
            workspaceObservers.append(center.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in
                guard let self else { return }
                if asleep { self.sleepReasons.insert(reason) } else { self.sleepReasons.remove(reason) }
                self.model.music.setSuspended(!self.sleepReasons.isEmpty)
            })
        }
    }
    private var reduceMotion: Bool { NSWorkspace.shared.accessibilityDisplayShouldReduceMotion }
    private func position(_ expanded: Bool, animated: Bool, duration: Double = 0.22, completion: (() -> Void)? = nil) {
        guard let screen = menuItem?.button?.window?.screen ?? NSScreen.screens.first ?? NSScreen.main else { completion?(); return }
        let visible = screen.visibleFrame // logical points, not physical display pixels
        let layout = IslandLayout.forVisibleFrame(visible)
        model.setLayout(layout)
        let frame = layout.frame(in: visible, expanded: expanded, placement: model.placement)
        if animated && !reduceMotion && panel.isVisible {
            NSAnimationContext.runAnimationGroup({ context in
                context.duration = duration
                context.timingFunction = CAMediaTimingFunction(name: .easeInEaseOut)
                panel.animator().setFrame(frame, display: true)
            }, completionHandler: { completion?() })
        } else { panel.setFrame(frame, display: true, animate: false); completion?() }
    }
    private func resizeForState(_ expanded: Bool) {
        resizeEpoch += 1
        let epoch = resizeEpoch
        if !expanded && (userSuppressed || !hasActivity) {
            dismissPanel(); return
        }
        // Never render old detail inside a shrinking clip, or crossfade two sets of labels.
        // On regular motion, only the shell morphs; content is switched once the frame is ready.
        if reduceMotion || !panel.isVisible {
            model.presentContent(expanded, visible: true)
            position(expanded, animated: false)
            return
        }
        // Keep the compact activity visible while its shell grows. On collapse,
        // swap compact content first so it is never clipped by the shrinking frame.
        if !expanded { model.presentContent(false,visible:true) }
        position(expanded, animated:true,duration:expanded ? 0.20 : 0.18) { [weak self] in
            guard let self,self.resizeEpoch == epoch else {return}
            self.model.presentContent(expanded,visible:true)
        }
    }
    private func revealPanel() {
        visibilityEpoch += 1; resizeEpoch += 1; dismissing = false
        model.presentContent(model.expanded, visible: true)
        panel.alphaValue = 1
        position(model.expanded, animated: false)
        if !panel.isVisible {
            if reduceMotion { panel.orderFrontRegardless() }
            else {
                panel.alphaValue = 0
                panel.orderFrontRegardless()
                NSAnimationContext.runAnimationGroup { context in
                    context.duration = 0.16; panel.animator().alphaValue = 1
                }
            }
        }
    }
    private func dismissPanel() {
        visibilityEpoch += 1; resizeEpoch += 1
        let epoch = visibilityEpoch
        guard panel.isVisible else { dismissing = false; panel.alphaValue = 1; return }
        if reduceMotion { dismissing = false; panel.orderOut(nil); panel.alphaValue = 1; return }
        dismissing = true
        NSAnimationContext.runAnimationGroup({ context in
            context.duration = 0.14; panel.animator().alphaValue = 0
        }, completionHandler: { [weak self] in
            guard let self, self.visibilityEpoch == epoch else { return }
            self.dismissing = false; self.panel.orderOut(nil); self.panel.alphaValue = 1
        })
    }
    private func activityChanged(_ active: Bool) {
        hasActivity = active
        guard !userSuppressed else { return }
        if active && (!panel.isVisible || dismissing) {
            model.setExpanded(false)
            revealPanel()
        } else if !active && panel.isVisible && !model.expanded { dismissPanel() }
    }
    @objc private func statusClicked(_ sender: NSStatusBarButton) {
        if NSApp.currentEvent?.type == .rightMouseUp || NSApp.currentEvent?.modifierFlags.contains(.control) == true {
            updateMenuState()
            actionMenu.popUp(positioning: nil, at: NSPoint(x: 0, y: 0), in: sender)
        } else if panel.isVisible && model.expanded { model.setExpanded(false) }
        else { showDetails() }
    }
    @objc private func showDetails() {
        userSuppressed = false
        UserDefaults.standard.set(false, forKey: "IslandFlow.activityHidden")
        model.music.setVisible(true)
        if panel.isVisible && !dismissing { model.setExpanded(true) }
        else { model.setExpanded(true); revealPanel() }
    }
    @objc private func hideActivity() {
        userSuppressed = true
        UserDefaults.standard.set(true, forKey: "IslandFlow.activityHidden")
        model.music.setVisible(false)
        if model.expanded { model.setExpanded(false) } else { dismissPanel() }
    }
    private func updateMenuState() {
        hoverMenuItem.state = model.hoverExpansion ? .on : .off
        placementMenu.items.forEach { $0.state = ($0.representedObject as? String) == model.placement.rawValue ? .on : .off }
    }
    @objc private func changePlacement(_ sender: NSMenuItem) {
        guard let raw=sender.representedObject as? String,let placement=IslandPlacement(rawValue:raw) else {return}
        resizeEpoch += 1
        model.setPlacement(placement)
        model.presentContent(model.expanded,visible:true)
        position(model.expanded,animated:false)
    }
    @objc private func toggleHover() { model.toggleHoverExpansion() }
    @objc private func chooseMediaSource() {
        model.setExpanded(false)
        NSApplication.shared.activate(ignoringOtherApps: true)
        let alert=NSAlert()
        alert.messageText="Источник музыки"
        alert.informativeText="Яндекс Музыка в Chrome требует отдельного расширения. Apple Music и Spotify работают с разрешением «Автоматизация» macOS. Глобальный системный Now Playing не открыт сторонним приложениям."
        alert.addButton(withTitle:"Яндекс Музыка · Chrome")
        alert.addButton(withTitle:"Apple Music")
        alert.addButton(withTitle:"Spotify")
        alert.addButton(withTitle:"Music Flow (дополнительно)")
        alert.addButton(withTitle:"Отмена")
        let answer=alert.runModal()
        if answer == .alertSecondButtonReturn || answer == .alertThirdButtonReturn {
            userSuppressed=false; UserDefaults.standard.set(false,forKey:"IslandFlow.activityHidden")
            let selected:MediaSource = answer == .alertSecondButtonReturn ? .appleMusic : .spotify
            let wasHidden = model.music.isHidden
            model.music.select(selected,ask:!wasHidden)
            model.music.setVisible(true,ask:wasHidden)
        } else if answer == .alertFirstButtonReturn { configureChrome() }
        else if answer.rawValue == 1003 { configureMusic() }
    }
    @objc private func disconnectChrome() {
        do {try ChromeSetup.unregister();if model.music.source == .chromeYandex {model.music.select(.appleMusic)}
            displayMessage("Связь с Chrome отключена","При желании удали расширение Island Flow в chrome://extensions.")
        } catch {displayMessage("Не удалось отключить связь","Файл настроек не изменён.")}
    }
    @objc private func configureChrome() {
        let prompt=NSAlert()
        prompt.messageText="Подключить Яндекс Музыку в Chrome"
        prompt.informativeText="Понадобится один раз установить локальное расширение. Оно имеет доступ только к music.yandex.ru и music.yandex.com и передаёт трек, исполнителя, позицию и доступную обложку локально на Mac. Пароли и история не читаются. Управление зависит от доступных кнопок плеера и аудиоэлемента."
        prompt.addButton(withTitle:"Настроить")
        prompt.addButton(withTitle:"Отмена")
        guard prompt.runModal() == .alertFirstButtonReturn else{return}
        do {try ChromeSetup.register()}catch{displayMessage("Не удалось подключить Chrome","Перемести приложение в «Программы» и повтори настройку.");return}
        userSuppressed=false;UserDefaults.standard.set(false,forKey:"IslandFlow.activityHidden")
        model.music.select(.chromeYandex);model.music.setVisible(true)
        let guide=NSAlert()
        guide.messageText="Один раз установи расширение"
        guide.informativeText="Открой chrome://extensions, включи режим разработчика и нажми «Загрузить распакованное расширение». Выбери папку ChromeExtension, которую сейчас покажу. Можно скопировать путь и вставить его в окне выбора через ⇧⌘G. Затем обнови Яндекс Музыку."
        guide.addButton(withTitle:"Показать папку")
        guide.addButton(withTitle:"Позже")
        guide.addButton(withTitle:"Копировать путь")
        let choice=guide.runModal()
        if choice == .alertThirdButtonReturn,let folder=ChromeSetup.extensionURL { NSPasteboard.general.clearContents();NSPasteboard.general.setString(folder.path,forType:.string) }
        if choice == .alertFirstButtonReturn, let folder=ChromeSetup.extensionURL {
            NSWorkspace.shared.activateFileViewerSelecting([folder])
            if let url=URL(string:"chrome://extensions") {NSWorkspace.shared.open(url)}
        }
    }
    @objc private func configureMusic() {
        model.setExpanded(false)
        NSApplication.shared.activate(ignoringOtherApps: true)
        let alert = NSAlert()
        alert.messageText = "Подключить Music Flow"
        alert.informativeText = "Введи 32-символьный код подключения из Music Flow. Island Flow обращается только к локальному Mac."
        let form = NSView(frame: NSRect(x: 0, y: 0, width: 300, height: 86))
        let portLabel = NSTextField(labelWithString: "Локальный порт")
        portLabel.frame = NSRect(x: 0, y: 55, width: 150, height: 20)
        let ports = NSPopUpButton(frame: NSRect(x: 155, y: 51, width: 145, height: 29), pullsDown: false)
        ports.addItems(withTitles: ["8766", "8765"])
        ports.selectItem(withTitle: String(model.music.selectedPort))
        let tokenLabel = NSTextField(labelWithString: "Код подключения")
        tokenLabel.frame = NSRect(x: 0, y: 26, width: 300, height: 19)
        let token = NSSecureTextField(frame: NSRect(x: 0, y: 0, width: 300, height: 24))
        token.placeholderString = "32 символа a–f и 0–9"
        let controls: [NSView] = [portLabel, ports, tokenLabel, token]
        controls.forEach { form.addSubview($0) }
        alert.accessoryView = form
        alert.addButton(withTitle: "Подключить")
        alert.addButton(withTitle: "Отмена")
        alert.window.initialFirstResponder = token
        if alert.runModal() == .alertFirstButtonReturn {
            let code = token.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
            token.stringValue = ""
            let port = Int(ports.titleOfSelectedItem ?? "") ?? 0
            guard MusicEndpoint(port: port, token: code) != nil else {
                displayMessage("Неверный формат кода", "Нужны ровно 32 строчные шестнадцатеричные цифры.")
                return
            }
            if !model.music.configure(port: port, token: code) {
                displayMessage("Не удалось сохранить код", "Проверь доступ к Связке ключей macOS. Настройки не изменены.")
            } else {
                userSuppressed = false; UserDefaults.standard.set(false, forKey: "IslandFlow.activityHidden")
                model.music.setVisible(true)
            }
        }
    }
    private func displayMessage(_ title: String, _ detail: String) {
        let alert = NSAlert()
        alert.messageText = title; alert.informativeText = detail
        alert.addButton(withTitle: "OK"); alert.runModal()
    }
    @objc private func disconnectMusic() {
        if !model.music.disconnect() {
            displayMessage("Не удалось удалить код", "Проверь доступ к Связке ключей macOS.")
        }
    }
    @objc private func quitApp() { NSApplication.shared.terminate(nil) }
    func applicationWillTerminate(_ notification: Notification) {
        if let observer = screenObserver { NotificationCenter.default.removeObserver(observer) }
        for observer in workspaceObservers { NSWorkspace.shared.notificationCenter.removeObserver(observer) }
        activityCancellable?.cancel()
        model.music.setVisible(false)
    }
}
private enum SingleInstance {
    // LaunchServices normally reuses a process. Also serialize concurrent open -n
    // and direct starts. The native messaging host never enters this path.
    static func acquire()->Bool {
        let dir=FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/IslandFlow")
        do {try FileManager.default.createDirectory(at:dir,withIntermediateDirectories:true)}
        catch {return false}
        let fd=open(dir.appendingPathComponent("instance.lock").path,O_CREAT|O_RDWR|O_CLOEXEC|O_NOFOLLOW,0o600)
        guard fd>=0 else{return false}
        var st=stat()
        guard fstat(fd,&st)==0, st.st_uid==getuid(), (st.st_mode & S_IFMT)==S_IFREG,
              flock(fd,LOCK_EX|LOCK_NB)==0 else {close(fd);return false}
        // Retained for process lifetime. The OS releases the lock even after a crash.
        return true
    }
}
@main struct IslandFlow {
    static func main() {
        if let origin=CommandLine.arguments.dropFirst().first,origin.hasPrefix("chrome-extension://"){ChromeNativeHost.run(origin:origin)}
        if CommandLine.arguments.contains("--self-test") {
            let model = IslandModel(hoverExpansion: true)
            precondition(model.timeText == "00:00")
            model.start(60); precondition(model.running && model.timeText == "01:00")
            model.toggleTimer(); precondition(model.paused && model.running && model.remaining == 60)
            model.toggleTimer(); precondition(!model.paused && model.running)
            var gesture=UpwardSwipe()
            precondition(!gesture.feed(dx:1,dy:10,phase:.began))
            precondition(gesture.feed(dx:0,dy:37,phase:.changed))
            precondition(!gesture.feed(dx:0,dy:56,phase:.changed))
            precondition(!gesture.feed(dx:30,dy:60,phase:.began))
            model.stop(); precondition(!model.running && model.remaining == 0)
            let demo = try! JSONDecoder().decode(BridgeStatus.self, from: Data("{\"title\":\"Тест\",\"kind\":\"music\"}".utf8))
            precondition(demo.kind == "music")
            model.pointerEntered(true)
            RunLoop.main.run(until: Date().addingTimeInterval(0.20)); precondition(model.expanded)
            model.pointerEntered(false); precondition(model.expanded)
            model.pointerEntered(true)
            RunLoop.main.run(until: Date().addingTimeInterval(0.21))
            precondition(model.expanded, "Re-enter did not cancel pending collapse")
            model.pointerEntered(false)
            RunLoop.main.run(until: Date().addingTimeInterval(0.25))
            precondition(!model.expanded, "Pointer exit did not collapse")
            let clickModel = IslandModel(hoverExpansion: false)
            clickModel.pointerEntered(true)
            RunLoop.main.run(until: Date().addingTimeInterval(0.20)); precondition(!clickModel.expanded)
            clickModel.setExpanded(true); precondition(clickModel.expanded)
            for visible in [CGRect(x:0,y:0,width:1920,height:1055), CGRect(x:0,y:0,width:2560,height:1415), CGRect(x:-1920,y:0,width:1920,height:1055)] {
                let layout = IslandLayout.forVisibleFrame(visible)
                let frame = layout.frame(in: visible, expanded: true)
                precondition(frame.midX == visible.midX && frame.maxY == visible.maxY && frame.width == 360 && frame.height == 216)
                for placement in IslandPlacement.allCases {
                    let small=layout.frame(in:visible,expanded:false,placement:placement)
                    let large=layout.frame(in:visible,expanded:true,placement:placement)
                    precondition(visible.contains(small) && visible.contains(large))
                    precondition(placement.bottom ? small.minY==large.minY : small.maxY==large.maxY)
                }
            }
            print("Timer, bridge decode, hover grace, intentional click and logical display geometry: PASS")
            MusicSelfTests.run()
            NativeMediaSelfTests.run()
            ChromeMediaSelfTests.run()
            return
        }
        guard SingleInstance.acquire() else { return }
        let app = NSApplication.shared
        let delegate = AppDelegate()
        app.delegate = delegate; app.setActivationPolicy(.accessory)
        app.run(); withExtendedLifetime(delegate) {}
    }
}
