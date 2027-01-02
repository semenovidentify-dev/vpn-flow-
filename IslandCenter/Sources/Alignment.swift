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

// The native pill remains owned by macOS. Our capsule occupies only our
// own temporary NSStatusItem space; never cover a foreign menu item.
struct SideBySide {
    static let quotaWidth: CGFloat = 166
    static let separation: CGFloat = 6

    struct Layout {
        let targetNativeMid: CGFloat
        let quota: CGRect
        let fits: Bool
        let combinedMid: CGFloat
    }

    static func layout(native: CGRect, companions: [CGRect], neighbors: [CGRect],
                       ownSpace: CGRect?, display: CGRect) -> Layout {
        var occupied = native
        // Privacy indicators may be attached to either side. Include only
        // contiguous protected pills, never merge an unrelated distant icon.
        var remaining = companions
        while let i = remaining.firstIndex(where: { c in
            c.minX <= occupied.maxX + 16 && c.maxX >= occupied.minX - 16
                && abs(c.midY-native.midY) <= max(native.height,c.height)/2
        }) {
            occupied = occupied.union(remaining.remove(at:i))
        }
        let start = max(occupied.maxX + separation, ownSpace?.minX ?? occupied.maxX + separation)
        let h: CGFloat = 26
        let quota = CGRect(x:start,y:native.midY-h/2,width:quotaWidth,height:h)
        let combined = occupied.union(quota)
        let target = native.midX + display.midX - combined.midX
        let spaceFits = ownSpace.map { area in
            quota.minX >= area.minX - 0.5 && quota.maxX <= area.maxX + 0.5 &&
            quota.midY >= area.minY - 2 && quota.midY <= area.maxY + 2
        } ?? false
        let fits = spaceFits && display.contains(quota) &&
            !neighbors.contains { $0.intersects(quota) } && !companions.contains { $0.intersects(quota) }
        return Layout(targetNativeMid:target,quota:quota,fits:fits,combinedMid:combined.midX)
    }
}
