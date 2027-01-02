import AppKit
import ApplicationServices
import Security

enum ApplePill {
    static let owner = "com.apple.MenuBarAgent"

    static func attr(_ item: AXUIElement, _ name: String) -> CFTypeRef? {
        var result: CFTypeRef?
        guard AXUIElementCopyAttributeValue(item, name as CFString, &result) == .success else {return nil}
        return result
    }
}

@MainActor final class Balance {
    private var items: [NSStatusItem] = []
    private var segments = 1
    func change(to width: CGFloat) {
        if width <= 0 {clear();return}
        if items.count < 2 {segments = max(1,Int(ceil(width / 190)))}
        while items.count < segments {
            let s = NSStatusBar.system.statusItem(withLength: width / CGFloat(segments))
            s.button?.title = ""
            s.button?.setAccessibilityIdentifier("IslandCenter.gap.\(items.count)")
            s.button?.setAccessibilityLabel("Отступ для Live Activities")
            s.button?.isEnabled = false
            items.append(s)
        }
        // AppKit may round each item's length up independently. Only the
        // final item carries a fractional point, even when the gap is split.
        let unit = floor(width / CGFloat(segments))
        for (index, item) in items.enumerated() {
            let v = index == items.count-1 ? width - unit * CGFloat(index) : unit
            if item.length != v {item.length = v}
        }
    }
    var leftEdge: CGFloat? {
        let spans = items.compactMap { $0.button?.window?.frame }.filter { $0.width > 0 && $0.minX > 0 }
        guard !spans.isEmpty,spans.count == items.count else {return nil}
        return spans.map(\.minX).min()
    }
    var geometry: String {
        items.compactMap { item in
            guard let w = item.button?.window else {return nil}
            return String(format:"%.1f…%.1f", w.frame.minX, w.frame.maxX)
        }.joined(separator:"  ")
    }
    func clear() {
        for item in items {NSStatusBar.system.removeStatusItem(item)}
        items.removeAll()
        segments = 1
    }
}
extension ApplePill {
    static func allowed(prompt: Bool = false) -> Bool {
        let options: [String:Any] = [
            kAXTrustedCheckOptionTargetBundleIdentifier as String:owner,
            kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String:prompt
        ]
        return AXIsProcessTrustedWithOptions(options as CFDictionary)
    }
    static func scan(_ pid: pid_t, _ screen: CGRect) -> MenuSample? {
        guard allowed() else { return nil }
        let app = AXUIElementCreateApplication(pid)
        AXUIElementSetMessagingTimeout(app, 0.18)
        var nodes: [AXUIElement] = [app]
        for name in [kAXExtrasMenuBarAttribute,kAXMenuBarAttribute,kAXMainWindowAttribute,kAXFocusedWindowAttribute] {
            if let v = attr(app,name), CFGetTypeID(v) == AXUIElementGetTypeID() {nodes.append(v as! AXUIElement)}
        }
        var result: CFTypeRef?
        let status = AXUIElementCopyAttributeValue(app,kAXWindowsAttribute as CFString,&result)
        nodes += result as? [AXUIElement] ?? []
        if status == .apiDisabled {
            var denied = MenuSample([],bounds:screen)
            denied.trace = "MenuBarAgent · AX " + String(status.rawValue)
            denied.denied = true
            return denied
        }
        var items: [MenuSample.Item] = []
        let start = ProcessInfo.processInfo.systemUptime
        var seen = Set<AXUIElement>()
        var liveFrames: [String] = []
        var musicNode: AXUIElement?
        var musicBox: CGRect?
        var ended = false
        func boxOf(_ node: AXUIElement) -> CGRect? {
            var box = CGRect.zero
            if let f = attr(node,"AXFrame"), CFGetTypeID(f) == AXValueGetTypeID(),
               AXValueGetValue(f as! AXValue,.cgRect,&box), !box.isEmpty {return box}
            guard let p = attr(node, kAXPositionAttribute), let s = attr(node,kAXSizeAttribute),
                  CFGetTypeID(p)==AXValueGetTypeID(),CFGetTypeID(s)==AXValueGetTypeID(),
                  AXValueGetValue(p as! AXValue,.cgPoint,&box.origin),
                  AXValueGetValue(s as! AXValue,.cgSize,&box.size) else {return nil}
            return box
        }
        func inspect(_ node: AXUIElement) -> Bool {
            let id = (attr(node,kAXIdentifierAttribute) as? String) ?? ""
            let role = (attr(node,kAXRoleAttribute) as? String) ?? ""
            let live = id.hasPrefix("live-activity-")
            let isIcon = live || id.hasPrefix("com.apple.menuextra.") || id.hasPrefix("av-module-pill-") ||
                [kAXMenuBarItemRole,kAXButtonRole,kAXCheckBoxRole,"AXMenuExtra","AXToggleButton"].contains(role)
            guard isIcon else {return false}
            let frame = boxOf(node)
            if live {
                if let b = frame {liveFrames.append(String(format:"%.1f,%.1f %.1f×%.1f",b.minX,b.minY,b.width,b.height))}
                else {liveFrames.append("нет рамки")}
            }
            guard let box = frame else {return false}
            let lower = id.lowercased()
            let exactNames = ["now playing","исполняется","сейчас играет","воспроизводится"]
            let isMusicID = lower.hasPrefix("live-activity-pill-") &&
                (lower.contains("mediaremote") || lower.contains("now-playing") || lower.contains("nowplaying"))
            let isMusicLabel = live && [kAXDescriptionAttribute,kAXTitleAttribute].contains { key in
                guard let label = attr(node,key) as? String else {return false}
                return exactNames.contains(label.lowercased().trimmingCharacters(in:.whitespacesAndNewlines))
            }
            if isMusicID || isMusicLabel { musicNode = node; musicBox = box }
            let entry = MenuSample.Item(id:id,box:box)
            guard !live || entry.live || entry.protected else {return false}
            if !items.contains(where:{$0.id == entry.id && $0.box == entry.box}) {items.append(entry)}
            return live || id.hasPrefix("av-module-pill-")
        }
        for _ in 0..<9 {
            var next: [AXUIElement] = []
            for item in nodes {
                guard seen.insert(item).inserted else {continue}
                if seen.count > 240 || ProcessInfo.processInfo.systemUptime - start > 1.4 {return nil}
                if inspect(item) {continue}
                next += attr(item,kAXChildrenAttribute) as? [AXUIElement] ?? []
            }
            if next.isEmpty {ended = true; break}
            nodes = next
        }
        // Some window layouts return the bar only through a point query scoped to its owner.
        if items.isEmpty && ended && status != .apiDisabled {
            for x in stride(from:screen.maxX-12,through:screen.midX-96,by:-22) {
                guard ProcessInfo.processInfo.systemUptime-start < 0.85 else {break}
                var hit: AXUIElement?
                if AXUIElementCopyElementAtPosition(app,Float(x),Float(screen.minY+14),&hit) != .success {continue}
                for _ in 0..<6 {
                    guard let node = hit,seen.insert(node).inserted else {break}
                    var ownerPID: pid_t = 0
                    guard AXUIElementGetPid(node,&ownerPID) == .success,ownerPID == pid else {break}
                    if inspect(node) {break}
                    guard let v = attr(node,kAXParentAttribute),CFGetTypeID(v)==AXUIElementGetTypeID() else {break}
                    hit = (v as! AXUIElement)
                }
            }
        }
        var sample = MenuSample(items,bounds:screen)
        if let pill = musicBox, let node = musicNode {
            sample.musicPill = pill
            // First prefer a public accessibility relation originating from
            // the exact identified Apple music pill, not a title or a click guess.
            var linked: [CGRect] = []
            var pending = [node]
            var linkedSeen = Set<AXUIElement>()
            for _ in 0..<4 {
                var more: [AXUIElement] = []
                for item in pending {
                    guard linkedSeen.insert(item).inserted, linkedSeen.count <= 48,
                          ProcessInfo.processInfo.systemUptime-start < 1.7 else {break}
                    if item != node, let box = boxOf(item),
                       let role = attr(item,kAXRoleAttribute) as? String,
                       ["AXPopover","AXWindow","AXDialog","AXSheet"].contains(role) { linked.append(box) }
                    more += attr(item,kAXChildrenAttribute) as? [AXUIElement] ?? []
                    if let ui = attr(item,"AXShownMenuUIElement"),CFGetTypeID(ui)==AXUIElementGetTypeID() {
                        let element = ui as! AXUIElement
                        if let box = boxOf(element) {linked.append(box)}
                        more.append(element)
                    }
                }
                if more.isEmpty {break}
                pending = more
            }
            if let rect = MusicPopupPlacement.select(pill:pill,candidates:linked,display:screen) {
                sample.musicPopup = rect
                sample.popupEvidence = "Связанный AX-элемент"
            } else {
                let expanded = (attr(node,"AXExpanded") as? NSNumber)?.boolValue == true
                // Only if the exact music pill reports expanded may a host
                // window of MenuBarAgent be considered as its companion panel.
                var candidates: [CGRect] = []
                if expanded {
                    for win in (attr(app,kAXWindowsAttribute) as? [AXUIElement] ?? []).prefix(14) {
                        if let rect = boxOf(win) {candidates.append(rect)}
                    }
                }
                if let rect = MusicPopupPlacement.select(pill:pill,candidates:candidates,display:screen) {
                    sample.musicPopup = rect
                    sample.popupEvidence = "AXExpanded + окно MenuBarAgent"
                } else {
                    // The native media service may host its own visible popup.
                    // Read geometry only for its exact Apple bundle/PID, never
                    // titles, images, content or other apps' window data.
                    let pids = Set(NSRunningApplication.runningApplications(withBundleIdentifier:"com.apple.MediaRemoteUIService").map(\.processIdentifier))
                    var mediaRects: [CGRect] = []
                    if !pids.isEmpty, let windows = CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]] {
                        for w in windows {
                            guard let owner = w[kCGWindowOwnerPID as String] as? NSNumber,
                                  pids.contains(owner.int32Value), ((w[kCGWindowAlpha as String] as? NSNumber)?.doubleValue ?? 1) > 0,
                                  let bounds = w[kCGWindowBounds as String] as? NSDictionary,
                                  let rect = CGRect(dictionaryRepresentation:bounds as CFDictionary) else {continue}
                            mediaRects.append(rect)
                        }
                    }
                    if let rect = MusicPopupPlacement.select(pill:pill,candidates:mediaRects,display:screen) {
                        sample.musicPopup = rect
                        sample.popupEvidence = "Видимое окно MediaRemoteUIService"
                    }
                }
            }
        }
        sample.trace = "AX \(status.rawValue) · \(seen.count) узл. · \(items.count) элем. · " + liveFrames.prefix(3).joined(separator:" / ")
        return sample
    }
}

final class PillReader {
    private let queue = DispatchQueue(label:"media.semenov.center.apple",qos:.utility)
    private var busy = false
    func sample(pid:pid_t,bounds:CGRect,done:@escaping(MenuSample?)->Void) {
        guard !busy else {return}
        busy = true
        queue.async { [self] in
            let result = ApplePill.scan(pid,bounds)
            DispatchQueue.main.async { [self] in busy = false; done(result) }
        }
    }
}

// The differential path examines only geometry, IDs and code identity of
// nearby Apple-owned windows. It never requests screen recording or titles.
@MainActor final class SystemPopupWindows {
    private var verified: [pid_t: Bool] = [:]
    private var checkedAt = Date.distantPast
    private func appleSystemProcess(_ pid: pid_t) -> Bool {
        if Date().timeIntervalSince(checkedAt) > 20 {verified.removeAll();checkedAt = Date()}
        if let result = verified[pid] {return result}
        guard let app = NSRunningApplication(processIdentifier:pid),
              let path = app.executableURL?.path,
              path.hasPrefix("/System/Library/") || path.hasPrefix("/System/Applications/") || path.hasPrefix("/usr/libexec/") else {
            verified[pid] = false;return false
        }
        var guest: SecCode?
        var req: SecRequirement?
        let attrs = [kSecGuestAttributePid as String:NSNumber(value:pid)] as CFDictionary
        let valid = SecCodeCopyGuestWithAttributes(nil,attrs,SecCSFlags(),&guest) == errSecSuccess &&
            SecRequirementCreateWithString("anchor apple" as CFString,SecCSFlags(),&req) == errSecSuccess &&
            guest.map {SecCodeCheckValidity($0,SecCSFlags(),req) == errSecSuccess} == true
        verified[pid] = valid
        return valid
    }
    func snapshot(anchor: CGRect, display: CGRect) -> [CGWindowID:CGRect] {
        var result: [CGWindowID:CGRect] = [:]
        guard let windows = CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]] else {return result}
        for w in windows {
            guard let owner = w[kCGWindowOwnerPID as String] as? NSNumber,
                  let id = w[kCGWindowNumber as String] as? NSNumber,
                  ((w[kCGWindowAlpha as String] as? NSNumber)?.doubleValue ?? 1) > 0,
                  let bounds = w[kCGWindowBounds as String] as? NSDictionary,
                  let r = CGRect(dictionaryRepresentation:bounds as CFDictionary),
                  MusicPopupPlacement.select(pill:anchor,candidates:[r],display:display) != nil,
                  appleSystemProcess(owner.int32Value) else {continue}
            result[id.uint32Value] = r
        }
        return result
    }
}
