import AppKit
import SwiftUI
import Foundation
import Darwin
import Combine
import QuartzCore
import ApplicationServices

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
    static let standard = IslandLayout(compact: CGSize(width: 208, height: 36), expanded: CGSize(width: 360, height: 174))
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
    let events=IslandEvents()
    private var quiet=false
    var manipulating=false
    @Published private(set) var hoverExpansion: Bool
    @Published private(set) var layout = IslandLayout.standard
    @Published private(set) var placement = IslandPlacement(rawValue: UserDefaults.standard.string(forKey: "IslandFlow.placement") ?? "") ?? .topCenter
    func setPlacement(_ value: IslandPlacement) {
        placement = value
        UserDefaults.standard.set(value.rawValue, forKey: "IslandFlow.placement")
    }
    let music = MediaHub()
    private var hoverCollapse: DispatchWorkItem?
    private var pointerHasEnteredExpanded=false
    private var hoverOpen: DispatchWorkItem?
    var onResize: ((Bool) -> Void)?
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
        guard !quiet,!manipulating,events.current==nil else{return}
        if inside {
            if expanded {pointerHasEnteredExpanded=true}
            // Mac activity details open on click by default; optional hover requires a deliberate dwell.
            if hoverExpansion && !expanded {
                let work = DispatchWorkItem { [weak self] in self?.setExpanded(true) }
                hoverOpen = work
                DispatchQueue.main.asyncAfter(deadline: .now() + .milliseconds(160), execute: work)
            }
            return
        }
        guard expanded && (hoverExpansion || pointerHasEnteredExpanded) else { return }
        let work = DispatchWorkItem { [weak self] in self?.setExpanded(false) }
        hoverCollapse = work
        DispatchQueue.main.asyncAfter(deadline: .now() + .milliseconds(180), execute: work)
    }
    func setExpanded(_ value: Bool) {
        hoverCollapse?.cancel(); hoverCollapse = nil
        hoverOpen?.cancel(); hoverOpen = nil
        guard expanded != value else { return }
        expanded=value
        pointerHasEnteredExpanded=false
        music.setExpanded(value)
        onResize?(value)
    }
    func setQuiet(_ value:Bool) {
        guard quiet != value else{return}
        quiet=value;events.setSuspended(value)
        if value {cancelHover()}
    }
    func cancelHover(){
        hoverCollapse?.cancel();hoverCollapse=nil
        hoverOpen?.cancel();hoverOpen=nil
    }
    deinit { cancelHover() }
}
// A restrained hover response, with the entire visible surface clickable.
private struct HoverSurface: ViewModifier {
    let radius: CGFloat
    @State private var hovering = false
    @Environment(\.isEnabled) private var enabled
    func body(content: Content) -> some View {
        content
            .background((hovering && enabled ? Color.primary.opacity(0.10) : Color.clear),
                        in: RoundedRectangle(cornerRadius: radius, style: .continuous))
            .contentShape(RoundedRectangle(cornerRadius: radius, style: .continuous))
            .onHover { hovering = $0 }
    }
}
// Native content hosting (not a glass sibling behind SwiftUI). Apple uses
// the contentView to adapt material and foreground together as the desktop changes.
#if compiler(>=6.2)
@available(macOS 26, *)
private final class NativeGlassContainer: NSView {
    private let glass=NSGlassEffectView()
    init(content:NSView) {
        super.init(frame:.zero)
        glass.contentView=content
        content.autoresizingMask=[.width,.height]
        glass.cornerRadius=18
        glass.frame=bounds
        glass.autoresizingMask=[.width,.height]
        addSubview(glass)
    }
    required init?(coder:NSCoder){fatalError("init(coder:) has not been implemented")}
    override func layout(){
        super.layout()
        glass.frame=bounds
        let t=min(1,max(0,(bounds.height-36)/138))
        glass.cornerRadius=min(bounds.height/2,18+10*t)
    }
}
#endif
private struct IslandGlass:NSViewRepresentable {
    func makeNSView(context:Context)->NSView {
        let view=NSVisualEffectView()
        view.material = .popover
        view.blendingMode = .behindWindow
        view.state = .active
        return view
    }
    func updateNSView(_ view:NSView,context:Context){}
}

private struct TouchStyle:ButtonStyle {
    @Environment(\.accessibilityReduceMotion) var reduced
    func makeBody(configuration:Configuration)->some View {
        configuration.label
            .opacity(configuration.isPressed ? 0.72 : 1)
            .scaleEffect(configuration.isPressed && !reduced ? 0.93 : 1)
            .animation(reduced ? nil : .spring(response:0.19,dampingFraction:0.84),value:configuration.isPressed)
    }
}
private struct Handle:View {
    @State private var over=false
    let side:Bool
    var body:some View {
        Group {
            if side {
                Image(systemName:"ellipsis").font(.system(size:12,weight:.bold))
                    .frame(width:30,height:32)
            } else {
                Capsule().frame(width:36,height:3).frame(width:76,height:14)
            }
        }.foregroundStyle(Color.primary.opacity(over ? 0.72 : 0.36))
            .contentShape(Rectangle()).onHover{over=$0}
            .accessibilityLabel("Перетянуть островок")
            .accessibilityHint("Положение также можно выбрать в меню Island Flow")
    }
}
struct IslandView: View {
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency
    @Environment(\.accessibilityReduceMotion) private var reduced
    @Environment(\.colorSchemeContrast) private var contrast
    @ObservedObject var model: IslandModel
    @ObservedObject var music: MediaHub
    @ObservedObject var events:IslandEvents
    let onCollapse: () -> Void
    let onMusicSettings: () -> Void
    private var accent: Color { .accentColor }
    private var muted: Color { .secondary }
    private var dissolve:Animation? {reduced ? nil : .easeInOut(duration:0.16)}
    var body:some View {
        GeometryReader { geo in
            let size=geo.size
            let t=min(1,max(0,(size.height-36)/138))
            let radius=min(size.height/2,18+10*t)
            let shape=RoundedRectangle(cornerRadius:radius,style:.continuous)
            ZStack(alignment:.topLeading){
                if let event=events.current {
                    card(event,size)
                        .id(event.id).transition(.opacity)
                } else {
                    player(size,t).transition(.opacity)
                }
            }
            .animation(dissolve,value:events.current?.id)
            .frame(width:size.width,height:size.height,alignment:.topLeading)
            .background {
                if reduceTransparency {
                    Color(nsColor: .windowBackgroundColor)
                } else {
                    #if compiler(>=6.2)
                    if #available(macOS 26,*) { Color.clear }
                    else { IslandGlass().allowsHitTesting(false) }
                    #else
                    IslandGlass().allowsHitTesting(false)
                    #endif
                }
            }
            .clipShape(shape)
            .foregroundStyle(.primary)
            .contentShape(shape)
            .onHover { inside in model.pointerEntered(inside) }
        }
    }
    private func card(_ event:IslandEvent,_ size:CGSize)->some View {
        VStack(spacing:4) {
            HStack(spacing:10) {
                Button(action:events.expand){
                    HStack(spacing:10){
                        if let icon=event.icon {
                            Image(nsImage:icon).resizable().scaledToFit().frame(width:36,height:36)
                        } else {
                            Image(systemName:"bell.fill").font(.title2).frame(width:36,height:36)
                        }
                        VStack(alignment:.leading,spacing:3){
                            Text(event.title).font(.system(size:14,weight:.semibold)).lineLimit(1)
                            Text(event.detail).font(.system(size:12.5)).foregroundStyle(muted).lineLimit(events.detailed && event.kind == .banner ? 3 : 1)
                        }.frame(maxWidth:.infinity,alignment:.leading)
                    }.contentShape(Rectangle())
                }.buttonStyle(TouchStyle()).accessibilityHint(events.detailed ? "Свернуть" : "Подробнее")
                if events.count>1 {Text("+\(events.count-1)").font(.caption).foregroundStyle(muted)}
                roundButton("xmark","Закрыть событие"){events.dismiss()}
            }.frame(height:events.detailed && event.kind == .banner ? 75 : 44)
            if events.detailed && size.height>=100 && event.kind != .banner {
                HStack {
                    Text(event.time,style:.time).monospacedDigit().foregroundStyle(muted)
                    Spacer()
                    if let id=event.bundle,event.kind != .quit,
                        !NSRunningApplication.runningApplications(withBundleIdentifier:id).isEmpty {
                        Button("Открыть",action:events.openSource).buttonStyle(.bordered)
                    } else {Text(event.kind.title).foregroundStyle(muted).lineLimit(1)}
                }.font(.callout).frame(height:32).transition(.opacity)
            }
        }.padding(.horizontal,15).padding(.top,16)
            .frame(width:size.width,height:size.height,alignment:.topLeading)
            .overlay(alignment:.top){Handle(side:false)}
    }
    private func player(_ size:CGSize,_ t:CGFloat)->some View {
        let compactSide:CGFloat=min(24,max(15,size.height-7))
        let side:CGFloat=compactSide+108*t
        let left:CGFloat=7+9*t
        let titleX:CGFloat=left+side+10
        let secondary:CGFloat=min(1,max(0,(t-0.31)/0.42))
        let title:String=music.trackTitle ?? "Музыка"
        return ZStack(alignment:.topLeading) {
            trackHeader(size:size,t:t,side:side,left:left,titleX:titleX,secondary:secondary,title:title)
            if t<0.7 { compactInteraction(size:size,t:t,title:title) }
            if t>0.38 { expandedInteraction(size:size,t:t,titleX:titleX,secondary:secondary) }
        }.frame(width:size.width,height:size.height,alignment:.topLeading)
    }
    private func trackHeader(size:CGSize,t:CGFloat,side:CGFloat,left:CGFloat,titleX:CGFloat,
                             secondary:CGFloat,title:String)->some View {
        let imageY:CGFloat=max(1,(size.height-side)/2)*(1-t)+32*t
        let titleY:CGFloat=max(0,(size.height-22)/2)*(1-t)+36*t
        let titleWidth:CGFloat=max(1,size.width-titleX-(52-36*t))
        let artistWidth:CGFloat=max(1,size.width-titleX-15)
        let fontSize:CGFloat=13+3*t
        let artistY:CGFloat=23+37*t
        let artID:String=music.playbackID+(music.artwork==nil ? "0":"1")
        return ZStack(alignment:.topLeading) {
            artwork(side)
                .id(artID).transition(.opacity)
                .animation(dissolve,value:music.playbackID)
                .offset(x:left,y:imageY)
            Text(title).lineLimit(1).truncationMode(.tail)
                .font(.system(size:fontSize,weight:.semibold))
                .foregroundStyle(.primary)
                .frame(width:titleWidth,height:22,alignment:.leading)
                .id(music.playbackID).transition(.opacity).animation(dissolve,value:music.playbackID)
                .offset(x:titleX,y:titleY)
            if secondary>0,let artist=music.artist,!artist.isEmpty {
                Text(artist)
                    .font(.system(size:13)).foregroundStyle(muted).lineLimit(1)
                    .frame(width:artistWidth,height:19,alignment:.leading)
                    .offset(x:titleX,y:artistY).opacity(Double(secondary))
            }
        }.frame(width:size.width,height:size.height,alignment:.topLeading)
    }
    private func compactInteraction(size:CGSize,t:CGFloat,title:String)->some View {
        let waveHeight:CGFloat=min(24,size.height)
        let waveY:CGFloat=max(0,(size.height-24)/2)
        let fade:Double=Double(max(0,1-t*2))
        let hitWidth:CGFloat=max(1,size.width-30)
        return ZStack(alignment:.topLeading) {
            Image(systemName:"waveform").font(.system(size:13,weight:.medium))
                .foregroundStyle(muted)
                .frame(width:18,height:waveHeight).offset(x:size.width-49,y:waveY)
                .opacity(fade).accessibilityHidden(true)
            Handle(side:true).frame(width:30,height:size.height).clipped()
                .offset(x:size.width-30,y:0).opacity(fade)
            Color.clear.frame(width:hitWidth,height:size.height)
                .contentShape(Rectangle()).onTapGesture{model.setExpanded(true)}
                .accessibilityElement(children:.ignore).accessibilityLabel(title)
                .accessibilityHint("Нажми, чтобы раскрыть")
                .accessibilityAddTraits(.isButton).accessibilityAction {model.setExpanded(true)}
        }.frame(width:size.width,height:size.height,alignment:.topLeading)
    }
    private func expandedInteraction(size:CGSize,t:CGFloat,titleX:CGFloat,secondary:CGFloat)->some View {
        let origin:CGFloat=max(6,titleX)
        let width:CGFloat=max(1,size.width-origin-16)
        let reveal:Double=Double(min(1,max(0,(t-0.48)/0.48)))
        return ZStack(alignment:.topLeading) {
            Handle(side:false).offset(x:size.width/2-38).opacity(Double(secondary))
            HStack(spacing:4) {
                roundButton("gearshape","Выбрать источник музыки",onMusicSettings)
                roundButton("chevron.up","Свернуть островок",onCollapse)
            }.offset(x:size.width-73,y:5).opacity(Double(secondary))
                .allowsHitTesting(t>0.96)
            VStack(spacing:7) {
                controls
                currentTimeline
            }
            .frame(width:width,height:88,alignment:.top)
            .offset(x:origin,y:86)
            .opacity(reveal)
            .allowsHitTesting(t>0.97).accessibilityHidden(t<0.97)
        }.frame(width:size.width,height:size.height,alignment:.topLeading)
    }
    @ViewBuilder private var currentTimeline:some View {
        if hasTrack, music.progressFraction != nil, let state=music.status?.state,
           let position=state.progress, let duration=state.duration {
            PlaybackProgress(position:position,duration:duration,playing:music.playing,sampledAt:music.sampledAt,music:music)
                .id(music.playbackID)
        }
    }
    private var hasTrack: Bool { music.trackTitle != nil }

    @ViewBuilder private func artwork(_ side: CGFloat) -> some View {
        let shape=RoundedRectangle(cornerRadius: side * 0.105, style: .continuous)
        if hasTrack, let art=music.artwork {
            Image(nsImage: art).resizable().scaledToFill()
                .frame(width:side,height:side).clipShape(shape)
                .accessibilityHidden(true)
        } else {
            Image(systemName:"music.note")
                .font(.system(size:side * 0.38,weight:.medium))
                .foregroundStyle(.secondary)
                .frame(width:side,height:side)
                .background(Color.primary.opacity(0.07),in:shape).accessibilityHidden(true)
        }
    }

    private func roundButton(_ icon:String, _ label:String, _ action:@escaping ()->Void) -> some View {
        Button(action:action) {
            Image(systemName:icon).font(.system(size:12,weight:.semibold))
                .foregroundStyle(muted).frame(width:31,height:26).modifier(HoverSurface(radius:13))
        }.buttonStyle(TouchStyle()).accessibilityLabel(label)
    }
    var controls: some View {
        Group {
            if hasTrack && MusicAction.allCases.contains(where:music.supports) {
                HStack(spacing:5) {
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
                    Text("Выбрать плеер").font(.system(size:13,weight:.medium))
                        .frame(maxWidth:.infinity,minHeight:38).modifier(HoverSurface(radius:19))
                }.buttonStyle(TouchStyle()).accessibilityHint("Подключить плеер с разрешения владельца")
            }
        }.frame(height:39)
    }
    private func musicButton(_ action: MusicAction, icon:String, label:String) -> some View {
        Button(action:{music.send(action)}) {
            Image(systemName:icon).font(.system(size:action == .toggle ? 23 : 21,weight:.semibold))
                .foregroundStyle(Color.primary.opacity(0.73))
                .frame(width:44,height:39)
                .modifier(HoverSurface(radius:15))
        }
        .buttonStyle(TouchStyle()).disabled(!music.canControl(action))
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
    @ObservedObject var music:MediaHub
    @State private var preview:Double?
    @State private var draggingID:String?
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
        let displayed=preview ?? elapsed
        let seekable=music.canSeek && !music.pending
        return VStack(spacing:0) {
            GeometryReader { geo in
                let w=max(1,geo.size.width)
                let offset=w*min(1,max(0,displayed/duration))
                ZStack(alignment:.leading){
                    Capsule().fill(Color.primary.opacity(0.12)).frame(height:4)
                    Capsule().fill(Color.accentColor).frame(width:offset,height:4)
                    if seekable {
                        Circle().fill(Color.accentColor).frame(width:preview==nil ? 7 : 11)
                            .offset(x:offset-(preview==nil ? 3.5 : 5.5))
                    }
                }.frame(width:w,height:24,alignment:.leading)
                    .contentShape(Rectangle())
                    .gesture(DragGesture(minimumDistance:0)
                        .onChanged{ v in
                            guard seekable else{return}
                            if draggingID==nil {draggingID=music.playbackID}
                            preview=duration*min(1,max(0,v.location.x/w))
                        }
                        .onEnded{ v in
                            if let id=draggingID,seekable {music.seek(min(max(0,duration-0.05),duration*min(1,max(0,v.location.x/w))),for:id)}
                            preview=nil;draggingID=nil
                        }).allowsHitTesting(seekable)
            }.frame(height:22)
            HStack {
                Text(stamp(displayed)).fixedSize()
                Spacer()
                Text("−"+stamp(max(0,duration-displayed))).fixedSize()
            }
        }.font(.system(size:11,weight:.medium)).monospacedDigit().foregroundStyle(.secondary)
            .accessibilityElement(children:.ignore).accessibilityLabel("Ход воспроизведения")
            .accessibilityValue(stamp(displayed)+" из "+stamp(duration))
            .accessibilityAdjustableAction{ direction in
                if seekable {music.seek(elapsed+(direction == .increment ? 10 : -10),for:music.playbackID)}
            }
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
    var grab:((CGPoint)->Bool)?
    var drag:((CGPoint,Bool)->Void)?
    var reverse:(()->Bool)?
    var interaction:((Bool)->Void)?
    private var moving=false,intercepted=false
    var isDraggingPanel:Bool {moving}
    func resetTracking(){moving=false;intercepted=false;interaction?(false)}
    var context:((NSEvent)->Void)?
    private var swipe=UpwardSwipe()
    override func sendEvent(_ event:NSEvent) {
        if event.type == .rightMouseDown || (event.type == .leftMouseDown && event.modifierFlags.contains(.control)) {
            context?(event);return
        }
        if event.type == .leftMouseDown {
            interaction?(true)
            moving=grab?(event.locationInWindow) == true
            intercepted=moving || reverse?() == true
            if intercepted{return}
        }
        if event.type == .leftMouseDragged && intercepted {
            if moving {drag?(NSEvent.mouseLocation,false)}
            return
        }
        if event.type == .leftMouseUp {
            let consumed=intercepted
            if moving {moving=false;drag?(NSEvent.mouseLocation,true)}
            if !consumed {super.sendEvent(event)}
            resetTracking()
            return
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
    private var eventItem:NSMenuItem!
    private var userSuppressed=UserDefaults.standard.bool(forKey:"IslandFlow.activityHidden")
    private let motion=WindowMotion()
    private var startMouse=CGPoint.zero,startFrame=CGRect.zero
    private var blocked:Bool {userSuppressed || !sleepReasons.isEmpty}
    private var workspaceObservers: [NSObjectProtocol] = []
    private var sleepReasons = Set<String>()
    func applicationDidFinishLaunching(_ notification: Notification) {
        panel = IslandPanel(contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        panel.isOpaque = false; panel.backgroundColor = .clear; panel.hasShadow = false
        panel.level = .floating; panel.hidesOnDeactivate = false; panel.isMovable = false
        panel.collectionBehavior = [.canJoinAllSpaces, .stationary]
        panel.isReleasedWhenClosed = false
        panel.collapse = { [weak self] in
            guard let self else{return}
            if self.model.events.current != nil {self.model.events.dismiss()}
            else {self.model.setExpanded(false)}
        }
        panel.interaction={ [weak self] pressed in
            self?.model.manipulating=pressed
            self?.model.events.setBusy(pressed)
        }
        panel.grab={ [weak self] point in self?.beginDrag(point) ?? false }
        panel.drag={ [weak self] point,done in self?.move(point,done:done) }
        panel.reverse={ [weak self] in
            guard let self,self.motion.resizing,self.model.events.current==nil else{return false}
            self.model.setExpanded(!self.model.expanded);return true
        }
        panel.context = { [weak self] event in
            guard let self,let view=self.panel.contentView else{return}
            self.updateMenuState()
            NSMenu.popUpContextMenu(self.actionMenu,with:event,for:view)
        }
        let hosting=NSHostingView(rootView:IslandView(model:model,music:model.music,events:model.events,
            onCollapse:{[weak self] in self?.model.setExpanded(false)},
            onMusicSettings:{[weak self] in self?.chooseMediaSource()}))
        hosting.sizingOptions=[]
        #if compiler(>=6.2)
        if #available(macOS 26,*) { panel.contentView=NativeGlassContainer(content:hosting) }
        else { panel.contentView=hosting }
        #else
        panel.contentView=hosting
        #endif
        model.onResize={ [weak self] _ in self?.refreshPanel() }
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
        eventItem=NSMenuItem(title:"События",action:nil,keyEquivalent:"")
        actionMenu.addItem(eventItem)
        let quit = NSMenuItem(title: "Выйти", action: #selector(quitApp), keyEquivalent: "q")
        quit.target = self; actionMenu.addItem(quit)
        model.events.onCount={ [weak self] n in
            guard let self,let button=self.menuItem.button else{return}
            button.image=NSImage(systemSymbolName:n>0 ? "bell.badge.fill" : "capsule.fill",accessibilityDescription:n>0 ? "Island Flow, есть события" : "Island Flow")
            button.image?.isTemplate=true
        }
        model.events.onChange={ [weak self] in self?.model.cancelHover();self?.refreshPanel() }
        activityCancellable=model.music.$status
            .receive(on:DispatchQueue.main).sink { [weak self] _ in
                guard let self else{return}
                self.model.events.music(self.model.music.status,source:self.model.music.source)
                self.refreshPanel()
            }
        model.setQuiet(blocked)
        if !blocked {model.events.prepare()}
        model.music.restore()
        model.music.setVisible(!userSuppressed)
        observeSleep()
        for note in [NSWorkspace.didActivateApplicationNotification,NSWorkspace.activeSpaceDidChangeNotification] {
            workspaceObservers.append(NSWorkspace.shared.notificationCenter.addObserver(forName:note,object:nil,queue:.main){[weak self] _ in self?.refreshPanel(animated:false)})
        }
        screenObserver = NotificationCenter.default.addObserver(forName: NSApplication.didChangeScreenParametersNotification, object: nil, queue: .main) { [weak self] _ in
            self?.refreshPanel(animated:false)
        }
    }
    private func observeSleep() {
        let center = NSWorkspace.shared.notificationCenter
        for (name, reason, asleep) in [(NSWorkspace.willSleepNotification, "system", true),
                                      (NSWorkspace.didWakeNotification, "system", false),
                                      (NSWorkspace.screensDidSleepNotification, "screen", true),
                                      (NSWorkspace.screensDidWakeNotification, "screen", false),
                                      (NSWorkspace.sessionDidResignActiveNotification,"session",true),
                                      (NSWorkspace.sessionDidBecomeActiveNotification,"session",false)] {
            workspaceObservers.append(center.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in
                guard let self else { return }
                if asleep { self.sleepReasons.insert(reason) } else { self.sleepReasons.remove(reason) }
                if asleep {
                    self.panel.resetTracking();self.model.setExpanded(false)
                }
                self.model.setQuiet(self.blocked)
                self.model.music.setSuspended(!self.sleepReasons.isEmpty)
                self.refreshPanel(animated:false)
            })
        }
    }
    private func screenForAnchor(_ saved:FloatingAnchor?)->NSScreen? {
        if let saved,let matching=NSScreen.screens.first(where:{$0.anchorID==saved.display}){return matching}
        if saved==nil, model.placement == .topCenter,let id=UserDefaults.standard.string(forKey:"IslandFlow.menuStripDisplay"),
           let matching=NSScreen.screens.first(where:{$0.anchorID==id}){return matching}
        return menuItem?.button?.window?.screen ?? NSScreen.screens.first ?? NSScreen.main
    }
    // The compact capsule can live in the real menu strip, not a synthetic
    // safe area or a right-hand NSStatusItem. macOS controls all other apps.
    static func menuStripFrame(screen:CGRect,visible:CGRect,width:CGFloat,centerFraction:CGFloat)->CGRect? {
        let inset=screen.maxY-visible.maxY
        guard inset>=18 else{return nil}
        let height=min(32,max(16,floor(inset-2)))
        let w=min(width,screen.width-16)
        let center=max(screen.minX+w/2+8,min(screen.maxX-w/2-8,screen.minX+centerFraction*screen.width))
        return CGRect(x:center-w/2,y:visible.maxY+floor((inset-height)/2),width:w,height:height)
    }
    private var stripFraction:CGFloat {
        let value=UserDefaults.standard.object(forKey:"IslandFlow.menuStripX") as? NSNumber
        return value.map{CGFloat($0.doubleValue)} ?? 0.5
    }
    private func refreshPanel(animated:Bool=true){
        let anchor=FloatingAnchor.saved
        guard let screen=screenForAnchor(anchor) else{motion.stop();panel.orderOut(nil);return}
        let event=model.events.current != nil
        let needed=(!blocked && (model.expanded || model.music.playing || event))
        if !needed {
            if !panel.isVisible {motion.stop();return}
            motion.go(panel,to:panel.frame,on:screen,visible:false,animated:animated && sleepReasons.isEmpty)
            return
        }
        if panel.isDraggingPanel {return}
        let bounds=screen.visibleFrame
        let layout=IslandLayout.forVisibleFrame(bounds)
        model.setLayout(layout)
        var frame=layout.frame(in:bounds,expanded:model.expanded,placement:model.placement)
        if event {
            let size=model.events.detailed ? CGSize(width:350,height:112) : CGSize(width:316,height:72)
            frame=IslandLayout(compact:size,expanded:size).frame(in:bounds,expanded:false,placement:model.placement)
        }
        if let anchor {frame=anchor.frame(frame.size,in:bounds)}
        frame.origin.x=frame.origin.x.rounded();frame.origin.y=frame.origin.y.rounded()
        let menuAligned=anchor==nil && model.placement == .topCenter
        if menuAligned {
            if !model.expanded && !event {
                guard let strip=Self.menuStripFrame(screen:screen.frame,visible:bounds,width:layout.compact.width,centerFraction:stripFraction) else {
                    if panel.isVisible {motion.go(panel,to:panel.frame,on:screen,visible:false,animated:animated,allowedBounds:screen.frame)} else {motion.stop()}
                    return
                }
                frame=strip
                panel.level = .statusBar
            } else {
                // Expand into the work area, preserving the user's centre.
                frame.origin.x=screen.frame.minX+screen.frame.width*stripFraction-frame.width/2
                frame=FloatingAnchor.place(frame,in:bounds)
                panel.level = .floating
            }
        } else {panel.level = .floating}
        motion.go(panel,to:frame,on:screen,visible:true,animated:animated && panel.screen==screen,
                  allowedBounds:menuAligned ? screen.frame : bounds)
    }
    private func beginDrag(_ p:CGPoint)->Bool {
        let f=panel.frame
        let header=f.height>44 && abs(p.x-f.width/2)<=38 && f.height-p.y<=14
        let side=f.height<=44 && p.x>=f.width-30
        guard (side || header),!motion.resizing else{return false}
        model.cancelHover();motion.stop();panel.alphaValue=1
        startMouse=NSEvent.mouseLocation;startFrame=f
        return true
    }
    private func move(_ point:CGPoint,done:Bool){
        guard let screen=NSScreen.screens.first(where:{$0.frame.contains(point)}) ?? panel.screen else{return}
        let dx=point.x-startMouse.x,dy=point.y-startMouse.y
        let proposed=startFrame.offsetBy(dx:dx,dy:dy)
        let inStrip=startFrame.height<=44 && point.y>=screen.visibleFrame.maxY
        if inStrip,let strip=Self.menuStripFrame(screen:screen.frame,visible:screen.visibleFrame,width:proposed.width,
                                                  centerFraction:(proposed.midX-screen.frame.minX)/screen.frame.width) {
            panel.level = .statusBar
            panel.setFrame(strip,display:true)
            if done {
                FloatingAnchor.saved=nil;model.setPlacement(.topCenter)
                UserDefaults.standard.set(Double((strip.midX-screen.frame.minX)/screen.frame.width),forKey:"IslandFlow.menuStripX")
                UserDefaults.standard.set(screen.anchorID,forKey:"IslandFlow.menuStripDisplay")
                refreshPanel(animated:false)
            }
        } else {
            panel.level = .floating
            let frame=FloatingAnchor.place(proposed,in:screen.visibleFrame,snap:true)
            panel.setFrame(frame,display:true)
            if done {
                FloatingAnchor.saved=FloatingAnchor(frame,in:screen.visibleFrame,display:screen.anchorID)
                refreshPanel(animated:false)
            }
        }
    }
    @objc private func statusClicked(_ sender: NSStatusBarButton) {
        if NSApp.currentEvent?.type == .rightMouseUp || NSApp.currentEvent?.modifierFlags.contains(.control) == true {
            updateMenuState()
            actionMenu.popUp(positioning: nil, at: NSPoint(x: 0, y: 0), in: sender)
        } else if model.events.current != nil { model.events.dismiss() }
        else if panel.isVisible && model.expanded { model.setExpanded(false) }
        else { showDetails() }
    }
    @objc private func showDetails() {
        userSuppressed = false
        UserDefaults.standard.set(false, forKey: "IslandFlow.activityHidden")
        model.setQuiet(blocked);model.music.setVisible(true)
        model.setExpanded(true);refreshPanel()
    }
    @objc private func hideActivity() {
        userSuppressed = true
        UserDefaults.standard.set(true, forKey: "IslandFlow.activityHidden")
        panel.resetTracking()
        model.setQuiet(true);model.music.setVisible(false)
        model.setExpanded(false);refreshPanel()
    }
    private func updateMenuState() {
        eventItem.submenu=model.events.makeMenu()
        eventItem.title=model.events.count>0 ? "События (\(model.events.count))" : "События"
        hoverMenuItem.state = model.hoverExpansion ? .on : .off
        placementMenu.items.forEach { $0.state = FloatingAnchor.saved==nil && ($0.representedObject as? String) == model.placement.rawValue ? .on : .off }
    }
    @objc private func changePlacement(_ sender: NSMenuItem) {
        guard let raw=sender.representedObject as? String,let placement=IslandPlacement(rawValue:raw) else {return}
        FloatingAnchor.saved=nil
        UserDefaults.standard.removeObject(forKey:"IslandFlow.menuStripX")
        UserDefaults.standard.removeObject(forKey:"IslandFlow.menuStripDisplay")
        model.setPlacement(placement)
        refreshPanel(animated:false)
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
            model.setQuiet(blocked)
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
        prompt.informativeText="Понадобится один раз установить локальное расширение. Оно работает только в Яндекс Музыке, может получить обложку с CDN Яндекса без cookies и передаёт трек, позицию и обложку локально на Mac. Пароли и история не читаются. Управление зависит от доступных функций плеера."
        prompt.addButton(withTitle:"Настроить")
        prompt.addButton(withTitle:"Отмена")
        guard prompt.runModal() == .alertFirstButtonReturn else{return}
        do {try ChromeSetup.register()}catch{displayMessage("Не удалось подключить Chrome","Перемести приложение в «Программы» и повтори настройку.");return}
        userSuppressed=false;UserDefaults.standard.set(false,forKey:"IslandFlow.activityHidden")
        model.setQuiet(blocked);model.music.select(.chromeYandex);model.music.setVisible(true)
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
                model.setQuiet(blocked);model.music.setVisible(true)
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
        motion.stop();activityCancellable?.cancel()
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
        if CommandLine.arguments.contains("--banner-fixture-ci"),
           ProcessInfo.processInfo.environment["GITHUB_ACTIONS"]=="true",
           ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted" {
            guard AXIsProcessTrusted() else{print("UNVERIFIED real banner: Accessibility not granted");return}
            let until=Date().addingTimeInterval(16)
            repeat {
                if VisibleBannerSource.scan().contains(where:{($0.0+" "+$0.1).contains("Island Flow CI verification 037")}) {
                    print("PASS actual visible macOS notification, synthetic sender and exact text");return
                }
                RunLoop.main.run(until:Date().addingTimeInterval(0.7))
            } while Date()<until
            print("UNVERIFIED actual banner: OS did not expose synthetic text on AX")
            return
        }
        if CommandLine.arguments.contains("--self-test") {
            let model = IslandModel(hoverExpansion: true)
            var gesture=UpwardSwipe()
            precondition(!gesture.feed(dx:1,dy:10,phase:.began))
            precondition(gesture.feed(dx:0,dy:37,phase:.changed))
            precondition(!gesture.feed(dx:0,dy:56,phase:.changed))
            precondition(!gesture.feed(dx:30,dy:60,phase:.began))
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
                precondition(frame.midX == visible.midX && frame.maxY == visible.maxY && frame.width == 360 && frame.height == 174)
                for placement in IslandPlacement.allCases {
                    let small=layout.frame(in:visible,expanded:false,placement:placement)
                    let large=layout.frame(in:visible,expanded:true,placement:placement)
                    precondition(visible.contains(small) && visible.contains(large))
                    precondition(placement.bottom ? small.minY==large.minY : small.maxY==large.maxY)
                }
            }
            let display=CGRect(x:0,y:0,width:1920,height:1080)
            let visible=CGRect(x:0,y:0,width:1920,height:1055)
            let strip=AppDelegate.menuStripFrame(screen:display,visible:visible,width:208,centerFraction:0.5)!
            precondition(strip.midX==960 && strip.minY>=visible.maxY && strip.maxY<=display.maxY && strip.height==23 && !strip.intersects(visible))
            precondition(AppDelegate.menuStripFrame(screen:display,visible:display,width:208,centerFraction:0.5)==nil)
            print("Bridge decode, hover grace, intentional click, native menu-strip geometry: PASS")
            for area in [CGRect(x:-1920,y:0,width:1920,height:1010),CGRect(x:0,y:-1080,width:1440,height:870)] {
                for dx in stride(from:-200,through:2000,by:17) {
                    let r=CGRect(x:area.minX+CGFloat(dx),y:area.maxY-20-CGFloat(dx),width:208,height:36)
                    let f=FloatingAnchor.place(r,in:area,snap:true)
                    let a=FloatingAnchor(f,in:area,display:"test")
                    precondition(area.contains(f) && area.contains(a.frame(IslandLayout.standard.expanded,in:area)))
                    let same=a.frame(f.size,in:area)
                    precondition(abs(same.minX-f.minX)<0.001 && abs(same.minY-f.minY)<0.001)
                }
                let near=CGRect(x:area.midX-101,y:area.maxY-42,width:208,height:36)
                let snap=FloatingAnchor.place(near,in:area,snap:true)
                precondition(snap.midX==area.midX && snap.maxY==area.maxY)
            }
            var spring=WindowSpring(value:36)
            for i in 0..<90 {
                spring.step(to:i<6 || i>=10 ? 174 : 36,dt:1.0/60)
                precondition(spring.value>30 && spring.value<220)
            }
            precondition(spring.value==174 && spring.speed==0)
            var q=EventQueue()
            let t=IslandEvent(kind:.test,title:"Island Flow",detail:"Тест")
            for n in 0...8 {_ = q.insert(IslandEvent(kind:.launch,title:String(n),detail:"Started"))}
            precondition(q.waiting.count==6)
            precondition(q.insert(t))
            precondition(!q.insert(t))
            precondition(q.pop()?.id==t.id && q.waiting.count==5)
            print("PASS movable span, centre / edge snap, reversal, bounded queue, priorities & duplicates")
            MusicSelfTests.run()
            NativeMediaSelfTests.run()
            ChromeMediaSelfTests.run()
            VisibleBannerSource.selfTest()
            return
        }
        guard SingleInstance.acquire() else { return }
        let app = NSApplication.shared
        let delegate = AppDelegate()
        app.delegate = delegate; app.setActivationPolicy(.accessory)
        app.run(); withExtendedLifetime(delegate) {}
    }
}
