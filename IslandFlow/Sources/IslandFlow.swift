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
    static let standard = IslandLayout(compact: CGSize(width: 208, height: 36), expanded: CGSize(width: 306, height: 168))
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
    let music = MediaHub()
    private var hoverCollapse: DispatchWorkItem?
    private var pointerHasEnteredExpanded=false
    private var openedByHover=false
    var hoverCorridorContainsMouse:(()->Bool)?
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
        guard !quiet,!manipulating else{return}
        if inside {
            if expanded {pointerHasEnteredExpanded=true}
            // Mac activity details open on click by default; optional hover requires a deliberate dwell.
            if hoverExpansion && !expanded {
                let work = DispatchWorkItem { [weak self] in self?.setExpanded(true,fromHover:true) }
                hoverOpen = work
                DispatchQueue.main.asyncAfter(deadline: .now() + .milliseconds(160), execute: work)
            }
            return
        }
        guard expanded && (openedByHover || pointerHasEnteredExpanded) else { return }
        scheduleHoverCollapse()
    }
    private func scheduleHoverCollapse(){
        hoverCollapse?.cancel()
        let work=DispatchWorkItem{[weak self] in
            guard let self,self.expanded,!self.quiet,!self.manipulating else{return}
            // A stationary pointer in the compact menu-strip, or moving from
            // that strip into the larger card, is not an intent to dismiss.
            if self.hoverCorridorContainsMouse?() == true {self.scheduleHoverCollapse();return}
            self.setExpanded(false)
        }
        hoverCollapse=work
        DispatchQueue.main.asyncAfter(deadline:.now() + .milliseconds(240),execute:work)
    }
    func setExpanded(_ value: Bool,fromHover:Bool=false) {
        hoverCollapse?.cancel(); hoverCollapse = nil
        hoverOpen?.cancel(); hoverOpen = nil
        guard expanded != value else { return }
        expanded=value
        if value {events.pruneFeed()}
        pointerHasEnteredExpanded=false;openedByHover=value && fromHover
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
// The compact row is a separate, permanent non-opaque menu-strip window.
// It never migrates into the native glass host during hover.
private struct CompactRow:View {
    @ObservedObject var music:MediaHub
    let toggle:()->Void
    var body:some View {
        Button(action:toggle) {
            GeometryReader { geo in
                HStack(spacing:7) {
                    if let image=music.artwork {
                        Image(nsImage:image).resizable().scaledToFill()
                            .frame(width:min(21,max(15,geo.size.height-5)),height:min(21,max(15,geo.size.height-5)))
                            .clipShape(RoundedRectangle(cornerRadius:4,style:.continuous))
                            .accessibilityHidden(true)
                    }
                    Text(music.trackTitle ?? "").font(.system(size:13,weight:.semibold))
                        .lineLimit(1).truncationMode(.tail).foregroundStyle(.primary)
                }.padding(.horizontal,6).frame(maxWidth:.infinity,maxHeight:.infinity,alignment:.center)
            }.contentShape(Rectangle())
        }.buttonStyle(.plain)
        .accessibilityLabel(music.trackTitle ?? "Island Flow")
        .accessibilityHint("Нажми, чтобы открыть или закрыть плеер")
    }
}
struct IslandView: View {
    @Environment(\.accessibilityReduceMotion) private var reduced
    @ObservedObject var presentation:SheetPresentation
    @ObservedObject var model: IslandModel
    @ObservedObject var music: MediaHub
    @ObservedObject var events:IslandEvents
    let onCollapse: () -> Void
    private var accent: Color { .accentColor }
    private var muted: Color { .secondary }
    private var dissolve:Animation? {reduced ? nil : .easeInOut(duration:0.16)}
    var body:some View {
        IslandMorphSurface(presentation:presentation){size in
            content(size:size,t:1)
        }
    }
    private func content(size:CGSize,t:CGFloat)->some View {
        ZStack(alignment:.topLeading){
            if let event=events.current,!model.expanded {
                card(event,size).id(event.id).transition(.opacity)
            } else {
                sheet(size:size,t:t).transition(.opacity)
            }
        }
        .animation(dissolve,value:events.current?.id)
        .frame(width:size.width,height:size.height,alignment:.topLeading)
    }
    private func sheet(size:CGSize,t:CGFloat)->some View {
        let playerHeight=min(size.height,IslandLayout.standard.expanded.height)
        let feedHeight=max(0,size.height-playerHeight)
        return VStack(spacing:0){
            player(CGSize(width:size.width,height:playerHeight),t)
            if feedHeight>1,!events.displayedFeed.isEmpty {
                NotificationFeedView(events:events)
                    .frame(width:size.width,height:feedHeight,alignment:.top)
                    .opacity(Double(min(1,feedHeight/34)))
                    .allowsHitTesting(model.expanded)
                    .transition(.opacity)
            }
        }.frame(width:size.width,height:size.height,alignment:.topLeading)
    }
    private func card(_ event:IslandEvent,_ size:CGSize)->some View {
        VStack(spacing:4) {
            HStack(spacing:10) {
                Button(action:{if event.kind == .banner {model.setExpanded(true)} else {events.expand()}}){
                    HStack(spacing:10){
                        if let avatar=event.senderAvatar {
                            ZStack(alignment:.bottomTrailing) {
                                Image(nsImage:avatar).resizable().scaledToFill().frame(width:36,height:36)
                                    .clipShape(RoundedRectangle(cornerRadius:8,style:.continuous))
                                if let icon=event.icon {
                                    Image(nsImage:icon).resizable().scaledToFit().frame(width:16,height:16)
                                }
                            }.frame(width:36,height:36)
                        } else if let icon=event.icon {
                            Image(nsImage:icon).resizable().scaledToFit().frame(width:36,height:36)
                        } else {
                            Image(systemName:"bell").font(.title3).foregroundStyle(.secondary).frame(width:36,height:36)
                        }
                        VStack(alignment:.leading,spacing:3){
                            if let app=event.applicationName {Text(app).font(.caption2).foregroundStyle(.secondary).lineLimit(1)}
                            Text(event.title).font(.system(size:14,weight:.semibold)).lineLimit(1)
                            Text(event.detail).font(.system(size:12.5)).foregroundStyle(muted).lineLimit(events.detailed && event.kind == .banner ? 3 : 1)
                        }.frame(maxWidth:.infinity,alignment:.leading)
                    }.contentShape(Rectangle())
                }.buttonStyle(.borderless).accessibilityHint(event.kind == .banner ? "Открыть музыку и уведомления" : (events.detailed ? "Свернуть" : "Подробнее"))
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
    }
    // Apple native Live Activity player proportions: square art, title and
    // artist, subdued state glyph, full-width native timeline and three
    // evenly spaced controls. System output selection lives in the context
    // menu, not an improvised extra player button.
    private func player(_ size:CGSize,_ t:CGFloat)->some View {
        VStack(spacing:8) {
            HStack(spacing:11) {
                artwork(54).contentShape(Rectangle()).onTapGesture(perform:onCollapse)
                VStack(alignment:.leading,spacing:3) {
                    Text(music.trackTitle ?? "Музыка").font(.headline)
                        .lineLimit(1).truncationMode(.tail)
                    if let artist=music.artist,!artist.isEmpty {
                        Text(artist).font(.subheadline).foregroundStyle(.secondary).lineLimit(1)
                    }
                }.frame(maxWidth:.infinity,alignment:.leading).contentShape(Rectangle()).onTapGesture(perform:onCollapse)
                if hasTrack {
                    Image(systemName:"waveform").font(.system(size:15,weight:.medium))
                        .foregroundStyle(.secondary).opacity(music.playing ? 0.8:0.35)
                        .frame(width:24,height:28)
                        .accessibilityLabel(music.playing ? "Воспроизведение":"На паузе")
                }
            }.frame(height:54)
            currentTimeline.frame(height:24)
            controls.frame(height:39)
        }.padding(.horizontal,16).padding(.top,16)
            .frame(width:size.width,height:size.height,alignment:.top)
    }
    @ViewBuilder private var currentTimeline:some View {
        if hasTrack, music.progressFraction != nil, let state=music.status?.state,
           let position=state.progress, let duration=state.duration {
            PlaybackProgress(position:position,duration:duration,playing:music.playing && model.expanded,sampledAt:music.sampledAt,music:music)
                .id(music.playbackID)
        }
    }
    private var hasTrack: Bool { music.trackTitle != nil }

    @ViewBuilder private func artwork(_ side: CGFloat) -> some View {
        let shape=RoundedRectangle(cornerRadius: side<28 ? 4:min(12,side*0.21), style: .continuous)
        if hasTrack, let art=music.artwork {
            Image(nsImage: art).resizable().scaledToFill()
                .frame(width:side,height:side).clipShape(shape)
                .accessibilityHidden(true)
        } else {
            shape.fill(side<28 ? Color.clear : Color.primary.opacity(0.05))
                .frame(width:side,height:side).accessibilityHidden(true)
        }
    }

    private func roundButton(_ icon:String, _ label:String, _ action:@escaping ()->Void) -> some View {
        Button(action:action) {
            Image(systemName:icon).font(.system(size:12,weight:.semibold))
                .foregroundStyle(muted).frame(width:31,height:26)
        }.buttonStyle(.borderless).accessibilityLabel(label)
    }
    var controls: some View {
        Group {
            if hasTrack && MusicAction.allCases.contains(where:music.supports) {
                HStack(spacing:31) {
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
                Text("Нет воспроизведения").font(.system(size:13)).foregroundStyle(muted)
            }
        }.frame(height:39)
    }
    private func musicButton(_ action: MusicAction, icon:String, label:String) -> some View {
        Button(action:{music.send(action)}) {
            Image(systemName:icon).font(.system(size:action == .toggle ? 27 : 26,weight:.semibold))
                .foregroundStyle(Color.primary.opacity(0.84))
                .frame(width:44,height:39)
                
        }
        .buttonStyle(.borderless).disabled(!music.canControl(action))
        .opacity(!music.supports(action) ? 0 : (music.canControl(action) || music.pending ? 1 : 0.4))
        .accessibilityHidden(!music.supports(action)).accessibilityLabel(label)
    }
}

// A single glass sheet owns the material. The rows have no separate glass
// backgrounds, and lifetime/clearing is local to this process.
private struct NotificationFeedView:View {
    @ObservedObject var events:IslandEvents
    var body:some View {
        VStack(spacing:0){
            header
            Divider()
            ScrollView(.vertical,showsIndicators:false) {
                LazyVStack(spacing:0) {
                    ForEach(events.feedGroups){group in
                        groupView(group)
                    }
                }
            }
        }
        .padding(.horizontal,16)
        .padding(.bottom,12)
        .frame(maxWidth:.infinity,maxHeight:.infinity,alignment:.top)
    }
    private var header:some View {
        HStack(spacing:8) {
            Text("Уведомления").font(.system(size:12.5,weight:.semibold)).foregroundStyle(.secondary)
            Spacer()
            if !events.feedItems.isEmpty {
                Button(action:events.clearFeed) {
                    Text("Очистить").font(.system(size:11.5,weight:.medium))
                        .foregroundStyle(.secondary)
                        .padding(.horizontal,6).padding(.vertical,4)
                }.buttonStyle(.borderless).help("Очистить только этот список. Системные уведомления останутся.")
                    .accessibilityLabel("Очистить местные уведомления")
            }
        }.frame(height:34)
    }
    private func groupView(_ group:NotificationFeedGroup)->some View {
        VStack(spacing:0){
            if group.entries.count>1,let bundle=group.bundle {
                HStack {
                    Text(group.applicationName ?? "Группа").font(.system(size:11.5,weight:.semibold)).foregroundStyle(.secondary).lineLimit(1)
                    Text("\(group.entries.count)").font(.system(size:10.5,weight:.medium)).foregroundStyle(.secondary)
                    Spacer()
                    Button(action:{events.dismissFeedGroup(bundle)}) {
                        Image(systemName:"xmark").font(.system(size:10,weight:.semibold)).foregroundStyle(.secondary).frame(width:24,height:22)
                    }.buttonStyle(.borderless).help("Скрыть группу только в Island Flow")
                        .accessibilityLabel("Скрыть группу в Island Flow")
                }.frame(height:24)
            }
            ForEach(group.entries){event in
                NotificationFeedRow(event:event,onDismiss:{events.dismissFeed(event.id)})
                Divider()
            }
        }
    }
}
private struct NotificationFeedRow:View {
    let event:IslandEvent
    let onDismiss:()->Void
    var body:some View {
        HStack(alignment:.center,spacing:10) {
            icon
            VStack(alignment:.leading,spacing:3) {
                HStack(spacing:5) {
                    if let app=event.applicationName {Text(app).font(.caption).foregroundStyle(.secondary).lineLimit(1)}
                    Spacer(minLength:0)
                    Text(event.time,style:.time).font(.caption).foregroundStyle(.secondary).monospacedDigit()
                }
                Text(event.title).font(.callout.weight(.semibold)).lineLimit(1)
                Text(event.detail).font(.subheadline).foregroundStyle(.secondary).lineLimit(2)
            }.frame(maxWidth:.infinity,alignment:.leading)
            Button(action:onDismiss) {
                Image(systemName:"xmark").font(.caption.weight(.semibold)).foregroundStyle(.secondary).frame(width:22,height:22)
            }.buttonStyle(.borderless).help("Скрыть только здесь")
                .accessibilityLabel("Скрыть уведомление в Island Flow")
        }
        .frame(height:63)
        .padding(.horizontal,3)
    }
    @ViewBuilder private var icon:some View {
        if let avatar=event.senderAvatar {
            ZStack(alignment:.bottomTrailing){
                Image(nsImage:avatar).resizable().scaledToFill().frame(width:34,height:34)
                    .clipShape(RoundedRectangle(cornerRadius:8,style:.continuous))
                if let app=event.icon {Image(nsImage:app).resizable().scaledToFit().frame(width:15,height:15)}
            }.frame(width:34,height:34)
        } else if let app=event.icon {
            Image(nsImage:app).resizable().scaledToFit().frame(width:34,height:34)
        } else {
            Image(systemName:"bell").font(.system(size:18,weight:.medium)).foregroundStyle(.secondary)
                .frame(width:34,height:34)
        }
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
    @State private var editing=false
    @State private var hovered=false
    @State private var directSeek:DispatchWorkItem?
    private func stamp(_ value:Double)->String {
        let s=Int(min(359999,max(0,value)))
        return s<3600 ? String(format:"%d:%02d",s/60,s%60) : String(format:"%d:%02d:%02d",s/3600,(s/60)%60,s%60)
    }
    var body: some View {
        Group {
            if playing {
                TimelineView(.periodic(from:sampledAt,by:1)) { context in
                    bar(min(duration,position+max(0,context.date.timeIntervalSince(sampledAt))))
                }
            } else { bar(min(duration,position)) }
        }
        .onChange(of:music.pending){_,pending in
            if !pending && !editing {preview=nil}
        }
        .onDisappear{directSeek?.cancel();directSeek=nil;preview=nil;draggingID=nil;editing=false}
    }
    private func commit(_ seconds:Double,_ id:String){
        guard music.canSeek,!music.pending,id==music.playbackID else{preview=nil;return}
        let target=max(0,min(max(0,duration-0.15),seconds))
        preview=target
        music.seek(target,for:id)
        if !music.pending {preview=nil}
    }
    private func binding(_ elapsed:Double)->Binding<Double>{
        Binding(get:{max(0,min(duration,preview ?? elapsed))},set:{ value in
            guard music.canSeek,!music.pending else{return}
            if editing {preview=value}
            else {
                // AppKit/SwiftUI may deliver a value just before its editing
                // callback. Coalesce keyboard/AX/tap changes and let an actual
                // drag take ownership before sending a single acknowledged seek.
                preview=value;directSeek?.cancel()
                let id=music.playbackID
                let work=DispatchWorkItem {
                    if !editing {commit(value,id)}
                }
                directSeek=work
                DispatchQueue.main.asyncAfter(deadline:.now() + .milliseconds(90),execute:work)
            }
        })
    }
    private func changeEditing(_ value:Bool,_ displayed:Double){
        if value {
            guard music.canSeek,!music.pending else{return}
            directSeek?.cancel();directSeek=nil
            editing=true;draggingID=music.playbackID;preview=preview ?? displayed
        } else {
            guard editing else{return}
            let id=draggingID,target=preview
            directSeek?.cancel();directSeek=nil;editing=false;draggingID=nil
            if let id,let target {commit(target,id)} else {preview=nil}
        }
    }
    @ViewBuilder private func slider(_ elapsed:Double,_ displayed:Double)->some View {
        let interacting=hovered || editing || preview != nil
        ZStack {
            // Apple menu-bar player has an unobtrusive progress track at rest.
            // Use the system ProgressView, not a painted/faked slider.
            ProgressView(value:max(0,min(displayed,duration)),total:max(0.001,duration))
                .progressViewStyle(.linear).controlSize(.large)
                .tint(Color.primary.opacity(0.55))
                .opacity(music.canSeek && interacting ? 0:1)
                .accessibilityHidden(music.canSeek)
                .accessibilityLabel("Ход воспроизведения")
                .accessibilityValue(stamp(displayed)+" из "+stamp(duration))
            if music.canSeek {
                // Real standard system Slider takes over on hover, keyboard/
                // accessibility adjustment or drag. It remains in the hit-test
                // tree at rest, so a first click never needs a second action.
                Slider(value:binding(elapsed),in:0...max(0.001,duration),
                       onEditingChanged:{changeEditing($0,displayed)}) {
                    Text("Ход воспроизведения")
                }
                .labelsHidden().controlSize(.regular)
                .tint(Color.primary.opacity(0.55))
                .opacity(interacting ? 1:0.015)
                .disabled(music.pending)
                .accessibilityLabel("Ход воспроизведения")
                .accessibilityValue(stamp(displayed)+" из "+stamp(duration))
            }
        }
        .contentShape(Rectangle())
        .onHover {hovered=$0}
        .animation(.easeInOut(duration:0.12),value:interacting)
    }
    private func bar(_ elapsed:Double)->some View {
        let displayed=max(0,min(duration,preview ?? elapsed))
        return HStack(spacing:8){
            Text(stamp(displayed)).fixedSize().font(.system(size:11,weight:.medium)).monospacedDigit().foregroundStyle(.secondary)
            slider(elapsed,displayed).frame(maxWidth:.infinity).frame(height:22)
            Text("−"+stamp(max(0,duration-displayed))).fixedSize().font(.system(size:11,weight:.medium)).monospacedDigit().foregroundStyle(.secondary)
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
    var collapseSwipeAt:((CGPoint)->Bool)?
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
            if collapseSwipeAt?(event.locationInWindow)==false {swipe=UpwardSwipe();super.sendEvent(event);return}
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
    private var compactPanel:IslandPanel!
    private var compactHosting:NSHostingView<CompactRow>!
    private var cachedPointerZone:CGRect?
    private var pointerGlobal:Any?,pointerLocal:Any?
    private var suppressUntilExit=false
    private var panelMouseTracking=false,menuTracking=false
    private var resourceInspector:ResourceInspector?
    private var codexInspector:CodexQuotaInspector?
    private var lastPointerSample:TimeInterval=0
    private var hosting: NSHostingView<IslandView>!
    private var menuItem: NSStatusItem!
    private var actionMenu: NSMenu!
    private var hoverMenuItem: NSMenuItem!
    private var outputMenuItem:NSMenuItem!
    private var choosingOutput=false
    private var screenObserver: NSObjectProtocol?
    private var hoverPoll:Timer?
    private var hoverInside:Bool?
    private var hoverInterval:TimeInterval=0
    private var activityCancellable: AnyCancellable?
    private var eventItem:NSMenuItem!
    private var userSuppressed=UserDefaults.standard.bool(forKey:"IslandFlow.activityHidden")
    private let sheetPresentation=SheetPresentation()
    private lazy var motion=WindowMotion(presentation:sheetPresentation)
    private var blocked:Bool {userSuppressed || !sleepReasons.isEmpty}
    private var workspaceObservers: [NSObjectProtocol] = []
    private var sleepReasons = Set<String>()
    func applicationDidFinishLaunching(_ notification: Notification) {
        panel = IslandPanel(contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        panel.isOpaque = false; panel.backgroundColor = .clear; panel.hasShadow = false;panel.animationBehavior = .none
        panel.level = .statusBar; panel.hidesOnDeactivate = false; panel.isMovable = false
        panel.collectionBehavior = [.canJoinAllSpaces, .stationary]
        panel.isReleasedWhenClosed = false
        panel.collapse = { [weak self] in
            guard let self else{return}
            if self.model.expanded {self.model.setExpanded(false)}
            else if self.model.events.current != nil {self.model.events.dismiss()}
        }
        panel.collapseSwipeAt={ [weak self] point in
            guard let self else{return true}
            return !(self.model.expanded && !self.model.events.displayedFeed.isEmpty && point.y<max(0,self.panel.frame.height-IslandLayout.standard.expanded.height))
        }
        panel.interaction={ [weak self] pressed in
            self?.setPointerInteraction(pressed)
        }
        panel.reverse={false}
        panel.context = { [weak self] event in
            guard let self,let view=self.panel.contentView else{return}
            self.setMenuInteraction(true);defer{self.setMenuInteraction(false)}
            self.updateMenuState()
            NSMenu.popUpContextMenu(self.actionMenu,with:event,for:view)
        }
        hosting=NSHostingView(rootView:IslandView(presentation:sheetPresentation,model:model,music:model.music,events:model.events,
            onCollapse:{[weak self] in self?.model.setExpanded(false)}))
        hosting.sizingOptions=[]
        panel.contentView=hosting
        compactPanel=IslandPanel(contentRect:.zero,styleMask:[.borderless,.nonactivatingPanel],backing:.buffered,defer:false)
        compactPanel.isOpaque=false;compactPanel.backgroundColor = .clear;compactPanel.hasShadow=false;compactPanel.animationBehavior = .none
        compactPanel.level = .statusBar;compactPanel.hidesOnDeactivate=false;compactPanel.isMovable=false
        compactPanel.collectionBehavior=[.canJoinAllSpaces,.stationary];compactPanel.isReleasedWhenClosed=false
        compactPanel.context={ [weak self] event in
            guard let self,let view=self.compactPanel.contentView else{return}
            self.setMenuInteraction(true);defer{self.setMenuInteraction(false)}
            self.updateMenuState();NSMenu.popUpContextMenu(self.actionMenu,with:event,for:view)
        }
        compactPanel.interaction={ [weak self] pressed in self?.setPointerInteraction(pressed) }
        compactHosting=NSHostingView(rootView:CompactRow(music:model.music,toggle:{[weak self] in
            guard let self else{return};if self.model.expanded{self.suppressUntilExit=true;self.model.setExpanded(false)}else{self.model.setExpanded(true)}
        }))
        compactHosting.sizingOptions=[];compactPanel.contentView=compactHosting
        // The single native SwiftUI glass effect remains mounted while hidden.
        model.onResize={ [weak self] _ in self?.refreshPanel() }
        model.hoverCorridorContainsMouse={ [weak self] in self?.mouseInsideMenuStripCorridor() ?? false }
        // 0.3.8: permanently centred by the owner\'s explicit preference.
        FloatingAnchor.saved=nil
        for key in ["IslandFlow.menuStripX","IslandFlow.menuStripDisplay","IslandFlow.placement"] {UserDefaults.standard.removeObject(forKey:key)}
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
        actionMenu.addItem(.separator())
        let resources=NSMenuItem(title:"Ресурсы Mac…",action:#selector(showResourceInspector),keyEquivalent:"")
        resources.target=self;actionMenu.addItem(resources)
        let codex=NSMenuItem(title:"Лимиты Codex…",action:#selector(showCodexInspector),keyEquivalent:"")
        codex.target=self;actionMenu.addItem(codex)
        actionMenu.addItem(.separator())
        let configure = NSMenuItem(title: "Источник музыки…", action: #selector(chooseMediaSource), keyEquivalent: "")
        configure.target = self; actionMenu.addItem(configure)
        outputMenuItem=NSMenuItem(title:"Устройство вывода звука",action:nil,keyEquivalent:"")
        actionMenu.addItem(outputMenuItem)
        let coverCheck=NSMenuItem(title:"Проверить обложку…",action:#selector(showCoverDiagnostic),keyEquivalent:"")
        coverCheck.target=self;actionMenu.addItem(coverCheck)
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
        model.events.onChange={ [weak self] in
            guard let self else{return}
            self.refreshPanel()
        }
        activityCancellable=model.music.$status
            .receive(on:DispatchQueue.main).sink { [weak self] _ in
                guard let self else{return}
                self.refreshPanel()
            }
        model.setQuiet(blocked)
        if !blocked {model.events.prepare()}
        model.music.restore()
        model.music.setVisible(!userSuppressed)
        refreshPanel(animated:false)
        if CommandLine.arguments.contains("--feed-fixture-ci"),ProcessInfo.processInfo.environment["GITHUB_ACTIONS"]=="true",ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted" {
            model.events.seedFeedFixtureForHostedCI();model.setExpanded(true);refreshPanel(animated:false)
            #if compiler(>=6.2)
            if #available(macOS 26,*) {print("Hosted native SwiftUI GlassEffectContainer; Reduce Transparency:",NSWorkspace.shared.accessibilityDisplayShouldReduceTransparency)}
            #endif
        }
        observeSleep()
        workspaceObservers.append(NSWorkspace.shared.notificationCenter.addObserver(forName:NSWorkspace.accessibilityDisplayOptionsDidChangeNotification,object:nil,queue:.main){[weak self] _ in self?.refreshPanel(animated:false)})
        workspaceObservers.append(NSWorkspace.shared.notificationCenter.addObserver(forName:NSWorkspace.didActivateApplicationNotification,object:nil,queue:.main){[weak self] _ in self?.refreshPanel(animated:false)})
        workspaceObservers.append(NSWorkspace.shared.notificationCenter.addObserver(forName:NSWorkspace.activeSpaceDidChangeNotification,object:nil,queue:.main){[weak self] _ in self?.model.setExpanded(false);self?.refreshPanel(animated:false)})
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
                    self.panel.resetTracking();self.compactPanel.resetTracking();self.model.setExpanded(false)
                }
                self.model.setQuiet(self.blocked)
                self.model.music.setSuspended(!self.sleepReasons.isEmpty)
                self.refreshPanel(animated:false)
            })
        }
    }
    private func currentScreen()->NSScreen? {
        menuItem?.button?.window?.screen ?? NSScreen.main ?? NSScreen.screens.first
    }
    // Real menu strip, not a second fake safe area. No app-window resizing.
    static func menuStripFrame(screen:CGRect,visible:CGRect,width:CGFloat,centerFraction:CGFloat=0.5)->CGRect? {
        let inset=screen.maxY-visible.maxY
        guard inset>=18 else{return nil}
        let height=min(32,max(16,floor(inset)))
        let w=min(width,screen.width-16)
        let center=max(screen.minX+w/2+8,min(screen.maxX-w/2-8,screen.minX+centerFraction*screen.width))
        return CGRect(x:center-w/2,y:screen.maxY-height,width:w,height:height)
    }
    static func anchoredFrame(strip:CGRect,size:CGSize)->CGRect {
        CGRect(x:strip.midX-size.width/2,y:strip.maxY-size.height,width:size.width,height:size.height)
    }
    static func sheetFrame(strip:CGRect,visible:CGRect,size:CGSize)->CGRect {
        // A separate Control Center-style tile, centred immediately below
        // the REAL menu bar. A small gap is part of the hover corridor.
        let top=min(strip.minY,visible.maxY)-8
        return CGRect(x:strip.midX-size.width/2,y:top-size.height,width:size.width,height:size.height)
    }
    private func setPointerInteraction(_ pressed:Bool){
        panelMouseTracking=pressed;updatePointerInteraction()
    }
    private func setMenuInteraction(_ pressed:Bool){
        menuTracking=pressed;updatePointerInteraction()
    }
    private func updatePointerInteraction(){
        let busy=panelMouseTracking || menuTracking
        model.manipulating=busy;model.events.setBusy(busy)
        if !busy {hoverInside=nil;samplePointer(force:true)}
    }
    private func samplePointer(force:Bool=false){
        // AppKit/SwiftUI controls can consume mouse-up in their own tracking
        // loop, so the panel's sendEvent may not receive it. Recover from the
        // actual public pressed-button state before sampling hover. Native
        // popup menus have a separate lock so they never collapse mid-choice.
        if panelMouseTracking && NSEvent.pressedMouseButtons & 1 == 0 {
            panelMouseTracking=false;model.manipulating=menuTracking
            model.events.setBusy(menuTracking);hoverInside=nil
        }
        guard let zone=cachedPointerZone,!model.manipulating else{return}
        let now=ProcessInfo.processInfo.systemUptime
        guard force || now-lastPointerSample>0.025 else{return}
        lastPointerSample=now
        let p=NSEvent.mouseLocation
        let inside=(hoverInside == true ? zone.insetBy(dx:-5,dy:-5):zone).contains(p)
        if suppressUntilExit {
            if inside{return};suppressUntilExit=false
        }
        if hoverInside != inside {
            hoverInside=inside
            model.pointerEntered(inside)
        }
    }
    private func syncHoverPolling(_ visible:Bool){
        guard visible,model.hoverExpansion,!blocked else{
            hoverPoll?.invalidate();hoverPoll=nil;hoverInside=nil;hoverInterval=0;suppressUntilExit=false
            if let global=pointerGlobal{NSEvent.removeMonitor(global);pointerGlobal=nil}
            if let local=pointerLocal{NSEvent.removeMonitor(local);pointerLocal=nil}
            return
        }
        if pointerGlobal==nil {pointerGlobal=NSEvent.addGlobalMonitorForEvents(matching:.mouseMoved){[weak self] _ in
            DispatchQueue.main.async{[weak self] in self?.samplePointer()}
        }}
        if pointerLocal==nil {pointerLocal=NSEvent.addLocalMonitorForEvents(matching:.mouseMoved){[weak self] event in
            self?.samplePointer();return event
        }}
        // Event-based hover with one low-frequency fallback for transparent
        // areas or systems where the global mouse monitor is unavailable.
        let interval:TimeInterval=model.expanded || model.events.current != nil ? 0.12:(pointerGlobal==nil ? 0.25:0.65)
        if hoverPoll != nil && hoverInterval==interval{return}
        hoverPoll?.invalidate();hoverInterval=interval
        let timer=Timer(timeInterval:interval,repeats:true){[weak self] _ in self?.samplePointer(force:true)}
        timer.tolerance=interval*0.25
        hoverPoll=timer;RunLoop.main.add(timer,forMode:.common)
        samplePointer(force:true)
    }
    private func mouseInsideMenuStripCorridor()->Bool {
        guard model.expanded else{return false}
        return cachedPointerZone?.insetBy(dx:-5,dy:-5).contains(NSEvent.mouseLocation) ?? false
    }
    private func refreshPanel(animated:Bool=true){
        guard let screen=currentScreen() else{
            cachedPointerZone=nil;syncHoverPolling(false);motion.stop();panel.orderOut(nil);compactPanel.orderOut(nil);return
        }
        let event=model.events.current != nil && !model.expanded
        let bounds=screen.visibleFrame,layout=IslandLayout.forVisibleFrame(bounds)
        model.setLayout(layout)
        let nativeStrip=Self.menuStripFrame(screen:screen.frame,visible:bounds,width:layout.compact.width)
        let showCompact=(!blocked && model.music.trackTitle != nil && nativeStrip != nil)
        if showCompact,let strip=nativeStrip {
            var frame=strip;frame.origin.x=frame.origin.x.rounded();frame.origin.y=frame.origin.y.rounded()
            let appearance=menuItem?.button?.effectiveAppearance
            if compactPanel.appearance?.name != appearance?.name {compactPanel.appearance=appearance}
            if compactPanel.frame != frame {compactPanel.setFrame(frame,display:true)}
            if !compactPanel.isVisible {compactPanel.orderFrontRegardless()}
        } else if compactPanel.isVisible {compactPanel.orderOut(nil)}
        let strip=nativeStrip ?? CGRect(x:screen.frame.midX-layout.compact.width/2,y:screen.frame.maxY-22,width:layout.compact.width,height:22)
        let showSheet = !blocked && (model.expanded || (event && nativeStrip != nil))
        let size:CGSize
        if event {size=model.events.detailed ? CGSize(width:350,height:112):CGSize(width:316,height:72)}
        else {size=CGSize(width:layout.expanded.width,height:min(bounds.height-16,layout.expanded.height+model.events.feedHeight))}
        var frame=Self.sheetFrame(strip:strip,visible:bounds,size:size)
        frame.origin.x=frame.origin.x.rounded();frame.origin.y=frame.origin.y.rounded()
        cachedPointerZone = nativeStrip.flatMap{base in showSheet ? base.union(frame).insetBy(dx:-5,dy:-5):(showCompact ? base:nil)}
        // Keep both hosting views in place. Changing the content of a visible
        // sheet never recreates glass or restarts its reveal animation.
        if showSheet {
            if !panel.isVisible {hosting.layoutSubtreeIfNeeded()}
            motion.go(panel,to:frame,on:screen,visible:true,animated:animated && sleepReasons.isEmpty,allowedBounds:screen.frame)
        } else if panel.isVisible || motion.closing {
            motion.go(panel,to:panel.frame,on:screen,visible:false,animated:animated && !blocked,allowedBounds:screen.frame)
        } else if panel.frame != frame {
            panel.setFrame(frame,display:false);hosting.layoutSubtreeIfNeeded()
        }
        syncHoverPolling(cachedPointerZone != nil)
    }
    @objc private func statusClicked(_ sender: NSStatusBarButton) {
        if NSApp.currentEvent?.type == .rightMouseUp || NSApp.currentEvent?.modifierFlags.contains(.control) == true {
            setMenuInteraction(true);defer{setMenuInteraction(false)}
            updateMenuState()
            actionMenu.popUp(positioning: nil, at: NSPoint(x: 0, y: 0), in: sender)
        } else if panel.isVisible && model.expanded { model.setExpanded(false) }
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
        panel.resetTracking();compactPanel.resetTracking()
        model.setQuiet(true);model.music.setVisible(false)
        model.setExpanded(false);refreshPanel()
    }
    private func updateMenuState() {
        outputMenuItem.submenu=makeOutputMenu()
        eventItem.submenu=model.events.makeMenu()
        eventItem.title=model.events.count>0 ? "События (\(model.events.count))" : "События"
        hoverMenuItem.state = model.hoverExpansion ? .on : .off
    }
    private func makeOutputMenu()->NSMenu {
        let menu=NSMenu(title:"Выход звука");menu.autoenablesItems=false
        let devices=AudioOutputHAL.devices(),selected=AudioOutputHAL.current()
        if devices.isEmpty {
            let item=NSMenuItem(title:"Нет доступных устройств",action:nil,keyEquivalent:"")
            item.isEnabled=false;menu.addItem(item)
        } else {
            for device in devices {
                let item=NSMenuItem(title:device.name,action:#selector(selectOutputDevice(_:)),keyEquivalent:"")
                item.target=self;item.representedObject=AudioDeviceItem(device)
                item.state=device.id==selected ? .on:.off;item.isEnabled = !choosingOutput;menu.addItem(item)
            }
        }
        return menu
    }
    @objc private func selectOutputDevice(_ item:NSMenuItem){
        guard !choosingOutput,let device=(item.representedObject as? AudioDeviceItem)?.device else{return}
        choosingOutput=true
        DispatchQueue.global(qos:.utility).async{[weak self] in
            let failure=AudioOutputHAL.choose(device)
            DispatchQueue.main.async{[weak self] in
                guard let self else{return};self.choosingOutput=false
                if let failure{self.displayMessage("Выход звука",failure)}
            }
        }
    }
    @objc private func toggleHover() { model.toggleHoverExpansion();refreshPanel(animated:false) }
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
    @objc private func showResourceInspector(){
        suppressUntilExit=true;model.setExpanded(false)
        if resourceInspector==nil{resourceInspector=ResourceInspector()}
        resourceInspector?.show()
    }
    @objc private func showCodexInspector(){
        suppressUntilExit=true;model.setExpanded(false)
        if codexInspector==nil{codexInspector=CodexQuotaInspector()}
        codexInspector?.show()
    }
    @objc private func showCoverDiagnostic(){ displayMessage("Обложка трека",model.music.coverDiagnostic) }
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
        syncHoverPolling(false);motion.stop();activityCancellable?.cancel()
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
                if let match=VisibleBannerSource.scan().first(where:{($0.0+" "+$0.1).contains("Island Flow CI verification 037")}) {
                    print("PASS actual visible macOS notification, synthetic sender and exact text")
                    let event=IslandEvent(kind:.banner,title:match.0,detail:match.1,bundle:match.2,senderAvatarData:match.3)
                    print(event.icon != nil && event.applicationName != nil ? "PASS actual synthetic banner resolved a real installed app icon":"UNVERIFIED source app icon: visible AX did not provide unambiguous identity")
                    return
                }
                RunLoop.main.run(until:Date().addingTimeInterval(0.7))
            } while Date()<until
            print("UNVERIFIED actual banner: OS did not expose synthetic text on AX")
            return
        }
        if CommandLine.arguments.contains("--codex-fixture-ci"),ProcessInfo.processInfo.environment["GITHUB_ACTIONS"]=="true",ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted" {CodexQuotaReader.hostedFixture();return}
        if CommandLine.arguments.contains("--self-test") {
            AudioOutputHAL.selfTest();MacResources.selfTest();CodexQuotaReader.selfTest();ChromeSnapshot.selfTest()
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
            RunLoop.main.run(until: Date().addingTimeInterval(0.30))
            precondition(!model.expanded, "Pointer exit did not collapse")
            var corridor=true
            model.hoverCorridorContainsMouse={corridor}
            model.pointerEntered(true)
            RunLoop.main.run(until: Date().addingTimeInterval(0.20));precondition(model.expanded)
            model.pointerEntered(false)
            RunLoop.main.run(until: Date().addingTimeInterval(0.77));precondition(model.expanded,"Stationary menu strip hover collapsed")
            corridor=false
            RunLoop.main.run(until: Date().addingTimeInterval(0.35));precondition(!model.expanded,"Hover corridor exit did not collapse")
            let clickModel = IslandModel(hoverExpansion: false)
            clickModel.pointerEntered(true)
            RunLoop.main.run(until: Date().addingTimeInterval(0.20)); precondition(!clickModel.expanded)
            clickModel.setExpanded(true); precondition(clickModel.expanded)
            for visible in [CGRect(x:0,y:0,width:1920,height:1055), CGRect(x:0,y:0,width:2560,height:1415), CGRect(x:-1920,y:0,width:1920,height:1055)] {
                let layout = IslandLayout.forVisibleFrame(visible)
                let frame = layout.frame(in: visible, expanded: true)
                precondition(frame.midX == visible.midX && frame.maxY == visible.maxY && frame.width == 306 && frame.height == 168)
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
            precondition(strip.midX==960 && strip.minY>=visible.maxY && strip.maxY==display.maxY && strip.height==25 )
            precondition(AppDelegate.menuStripFrame(screen:display,visible:display,width:208,centerFraction:0.5)==nil)
            let big=AppDelegate.sheetFrame(strip:strip,visible:visible,size:CGSize(width:360,height:154))
            let card=AppDelegate.sheetFrame(strip:strip,visible:visible,size:CGSize(width:316,height:72))
            precondition(big.midX==strip.midX && big.maxY==visible.maxY-8 && card.midX==strip.midX && card.maxY==big.maxY)
            precondition(strip.union(big).contains(CGPoint(x:strip.midX,y:visible.maxY-4)))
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
                spring.step(to:i<6 || i>=10 ? 154 : 36,dt:1.0/60)
                precondition(spring.value>30 && spring.value<220)
            }
            precondition(spring.value==154 && spring.speed==0)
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
            ObservedBannerFeed.selfTest()
            return
        }
        guard SingleInstance.acquire() else { return }
        let app = NSApplication.shared
        let delegate = AppDelegate()
        app.delegate = delegate; app.setActivationPolicy(.accessory)
        app.run(); withExtendedLifetime(delegate) {}
    }
}
