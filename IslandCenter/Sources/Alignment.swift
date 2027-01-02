import Foundation

// Positions are in Quartz points, including on scaled external displays.
struct Alignment {
    enum Step: Equatable {case width(CGFloat), centered, wait, unsupported}
    private(set) var space: CGFloat = 0
    private var lastMid: CGFloat?
    private var previousSpace: CGFloat = 0
    private var attempts = 0, stable = 0, noMovement = 0, outside = 0
    private(set) var locked = false

    mutating func update(x: CGFloat, target: CGFloat, width: CGFloat, scale: CGFloat) -> Step {
        guard x.isFinite, target.isFinite, width >= 480, scale > 0 else {return .unsupported}
        let delta = x - target
        if abs(delta) <= max(0.5, 1 / scale) {
            outside = 0
            if locked { return .centered }
            stable += 1
            if stable < 2 { return .wait }
            locked = true
            attempts = 0
            noMovement = 0
            lastMid = nil
            return .centered
        }
        stable = 0
        if locked {
            outside += 1
            if outside < 2 {return .wait}
            locked = false
            outside = 0
        }
        if let prior = lastMid {
            let shift = prior - x
            let expected = space - previousSpace
            if abs(shift) < 0.4 && abs(expected) >= 1 {
                noMovement += 1
                return noMovement < 3 ? .wait : .unsupported
            }
            if abs(expected) > 10 && shift * expected < -10 {return .unsupported}
        }
        noMovement = 0
        let maxLength = min(1050, width * 0.47)
        guard attempts < 7, space + delta > 0, space + delta <= maxLength else {return .unsupported}
        let initial = space == 0 ? min(delta, 42) : space + delta
        let newWidth = (initial * scale).rounded() / scale
        guard newWidth >= 1, newWidth != space else {return .unsupported}
        previousSpace = space
        lastMid = x
        space = newWidth
        attempts += 1
        return .width(space)
    }
}

struct MenuSample {
    struct Item {
        let id: String
        let box: CGRect
        var protected: Bool {id.contains("AXVisualSupportAgent") || id.hasPrefix("av-module-pill-")}
        var live: Bool {
            if protected {return false}
            return id.hasPrefix("live-activity-pill-") || id == "live-activity-pill"
                || id.hasPrefix("live-activity-stack-")
        }
    }
    var trace = ""
    var denied = false
    var musicAnchor: CGRect?
    var companions: [Item] = []
    var group: CGRect?
    var count: Int = 0
    var neighbors: [Item] = []
    var valid = true

    init(_ items:[Item], bounds: CGRect) {
        let visible = items.filter {
            $0.box.width >= 6 && $0.box.width <= 480 && $0.box.height >= 8 && $0.box.height <= 64 &&
            bounds.contains(CGPoint(x:$0.box.midX, y:$0.box.midY)) && $0.box.midY - bounds.minY < 41
        }
        let targets = visible.filter(\.live)
        let rects = targets.map(\.box)
        for rect in rects {
            group = group.map { $0.union(rect) } ?? rect
        }
        count = targets.count
        guard let group else {return}
        // The temporary screen-sharing pill is attached to Live Activities
        // by MenuBarAgent. It must remain visible, but is not part of the target.
        companions = visible.filter(\.protected)
        neighbors = visible.filter {
            !$0.live && !$0.protected && !$0.id.contains("IslandCenter.gap.") && $0.box.intersection(group).isEmpty
        }
        // Never center a range containing a non-activity status icon.
        let spansIcon = visible.contains { item in
            !item.live && group.contains(CGPoint(x:item.box.midX,y:item.box.midY)) &&
            !rects.contains(where: { $0.contains(CGPoint(x:item.box.midX,y:item.box.midY)) })
        }
        valid = !spansIcon && group.width <= min(500, bounds.width * 0.4)
    }
    // Compare the original extras with the next settled layout, without retaining titles.
    func keptNeighbors(from baseline: MenuSample, tolerance: CGFloat = 2) -> Bool {
        guard !baseline.neighbors.isEmpty else {return false}
        for old in baseline.companions {
            if !companions.contains(where: { $0.id == old.id }) {return false}
        }
        var remaining = neighbors
        for old in baseline.neighbors {
            guard let idx = remaining.firstIndex(where: { other in
                old.id == other.id && abs(old.box.midX - other.box.midX) <= tolerance &&
                abs(old.box.width - other.box.width) <= tolerance
            }) else {return false}
            remaining.remove(at:idx)
        }
        return true
    }
}

// The original 1.3 spacer algorithm stays untouched. This only converts
// its measured musical center into a click target for the known monitor.
struct QuotaAnchor {
    static func estimated(centerX: CGFloat, appKitScreen: CGRect, quartzScreen: CGRect,
                          menuHeight: CGFloat) -> CGRect? {
        guard abs(appKitScreen.width-1920) <= 1, abs(appKitScreen.height-1080) <= 1,
              abs(quartzScreen.width-1920) <= 1, abs(quartzScreen.height-1080) <= 1,
              (24...36).contains(menuHeight), abs(centerX-appKitScreen.midX) <= 1 else {return nil}
        let x = quartzScreen.minX + (centerX-appKitScreen.minX)*quartzScreen.width/appKitScreen.width
        // Observed 1.3 on the user's display: 59 × 24 pt at y=3.
        return CGRect(x:x-29.5,y:quartzScreen.minY+3,width:59,height:24)
    }
    static func estimatedPopup(anchor: CGRect, display: CGRect) -> CGRect {
        let w: CGFloat = 306
        let x = min(display.maxX-w-4,max(display.minX+4,anchor.midX-w/2))
        return CGRect(x:x,y:display.minY+30,width:w,height:184)
    }
}
struct QuotaClick {
    private(set) var started: Date?
    var armed: Bool {started != nil}
    mutating func begin(_ now: Date) {started = now}
    mutating func close() {started = nil}
    func elapsed(_ now: Date) -> TimeInterval {started.map {now.timeIntervalSince($0)} ?? .infinity}
}

struct MusicPopupPlacement {
    static func select(pill: CGRect, candidates: [CGRect], display: CGRect) -> CGRect? {
        let eligible = candidates.filter { p in
            p.width >= 160 && p.width <= 640 && p.height >= 80 && p.height <= 720 &&
            p.minY >= pill.minY && p.minY <= pill.maxY + 64 &&
            p.maxY < display.maxY && p.minX >= display.minX && p.maxX <= display.maxX &&
            p.minX-24 <= pill.midX && p.maxX+24 >= pill.midX
        }
        var unique: [CGRect] = []
        for r in eligible {
            if !unique.contains(where: {
                abs($0.minX-r.minX) <= 3 && abs($0.minY-r.minY) <= 3 &&
                abs($0.width-r.width) <= 6 && abs($0.height-r.height) <= 6
            }) { unique.append(r) }
        }
        return unique.count == 1 ? unique[0] : nil
    }
    static func quotaBelow(popup: CGRect, display: CGRect) -> CGRect? {
        let height: CGFloat = 142
        let width = min(420,max(245,popup.width))
        let x = min(display.maxX-width-4,max(display.minX+4,popup.midX-width/2))
        let y = popup.maxY+8
        let r = CGRect(x:x,y:y,width:width,height:height)
        return display.contains(r) ? r : nil
    }
}


enum DisplayConversion {
    static func quartzPoint(_ point: CGPoint, appKit: CGRect, quartz: CGRect) -> CGPoint {
        CGPoint(x:quartz.minX+(point.x-appKit.minX)*quartz.width/appKit.width,
                y:quartz.minY+(appKit.maxY-point.y)*quartz.height/appKit.height)
    }
    static func appKitRect(_ rect: CGRect, appKit: CGRect, quartz: CGRect) -> CGRect {
        CGRect(x:appKit.minX+(rect.minX-quartz.minX)*appKit.width/quartz.width,
               y:appKit.maxY-(rect.maxY-quartz.minY)*appKit.height/quartz.height,
               width:rect.width*appKit.width/quartz.width,height:rect.height*appKit.height/quartz.height)
    }
}

// The actual button gesture is authoritative. A native window candidate
// is only geometry, never a signal that the user closed the music panel.
struct QuotaPress {
    enum Decision: Equatable {case none, open, close}
    private var pendingOpen = false
    mutating func leftDown(anchor: Bool, armed: Bool, withinPanel: Bool) -> Decision {
        pendingOpen = false
        if anchor {
            if armed {return .close}
            pendingOpen = true
            return .none
        }
        return armed && !withinPanel ? .close : .none
    }
    mutating func leftUp(anchor: Bool) -> Decision {
        let open = pendingOpen && anchor
        pendingOpen = false
        return open ? .open : .none
    }
    mutating func rightDown(armed: Bool, withinPanel: Bool) -> Decision {
        pendingOpen = false
        return armed && !withinPanel ? .close : .none
    }
    mutating func cancel() {pendingOpen = false}
}

// Two stable samples reject a momentary state fluctuation without storing
// input events. Each genuine press/release produces exactly one edge.
struct ButtonEdgeFilter {
    enum Edge: Equatable {case none, down, up}
    private var stable: Bool
    private var candidate: Bool
    private var count = 0
    init(initial: Bool = false) {stable=initial;candidate=initial}
    mutating func sample(_ raw: Bool) -> Edge {
        if raw == stable {candidate=raw;count=0;return .none}
        if raw == candidate {count += 1} else {candidate=raw;count=1}
        guard count >= 2 else {return .none}
        stable=raw;count=0
        return raw ? .down : .up
    }
}
// Window observations are advisory geometry. Confirm one stable frame,
// then keep it until the user's current open session ends.
struct StablePopupGeometry {
    private var candidate: CGRect?
    private var count=0
    private(set) var verified: CGRect?
    mutating func observe(_ next: CGRect?) -> CGRect? {
        if let verified {return verified}
        guard let next else {candidate=nil;count=0;return nil}
        if let old = candidate,
           abs(old.minX-next.minX)<=2, abs(old.minY-next.minY)<=2,
           abs(old.width-next.width)<=3, abs(old.height-next.height)<=3 {count += 1}
        else {candidate=next;count=1}
        if count>=3 {verified=next}
        return verified
    }
}
enum PopupHitRegion {
    static func contains(_ point:CGPoint,actual:CGRect?,anchor:CGRect,display:CGRect) -> Bool {
        // The separate read-only tile is outside Apple's native popover.
        // Its visible bounds take priority over forgiving native edge padding.
        let popup = actual ?? QuotaAnchor.estimatedPopup(anchor:anchor,display:display)
        if MusicPopupPlacement.quotaBelow(popup:popup,display:display)?.contains(point) == true {return false}
        return popup.insetBy(dx:-12,dy:-10).contains(point)
    }
}

struct NativePopupEvidence {
    let id: UInt32
    let box: CGRect
    func stillVisible(in windows: [UInt32:CGRect]) -> Bool {
        guard let r = windows[id] else {return false}
        return abs(r.midX-box.midX)<=3 && abs(r.midY-box.midY)<=3 &&
            abs(r.width-box.width)<=4 && abs(r.height-box.height)<=4
    }
}
