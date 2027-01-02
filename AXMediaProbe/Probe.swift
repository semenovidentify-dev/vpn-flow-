import AppKit
import ApplicationServices
import CoreGraphics

// Hosted synthetic test only. User-facing provider must scope to exact visible
// Now Playing nodes and never emit unrelated UI text or auto-open system menus.
guard ProcessInfo.processInfo.environment["GITHUB_ACTIONS"]=="true",ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted" else{exit(2)}
func a(_ e:AXUIElement,_ name:String)->CFTypeRef? {var v:CFTypeRef?;return AXUIElementCopyAttributeValue(e,name as CFString,&v) == .success ? v:nil}
func s(_ e:AXUIElement,_ name:String)->String { (a(e,name) as? String ?? "").replacingOccurrences(of:"\n",with:" ").prefix(220).description }
func frame(_ e:AXUIElement)->CGRect? {
    guard let p=a(e,"AXPosition"),let z=a(e,"AXSize"),CFGetTypeID(p)==AXValueGetTypeID(),CFGetTypeID(z)==AXValueGetTypeID() else{return nil}
    var pt=CGPoint.zero,size=CGSize.zero
    guard AXValueGetValue(p as! AXValue,.cgPoint,&pt),AXValueGetValue(z as! AXValue,.cgSize,&size) else{return nil}
    return CGRect(origin:pt,size:size)
}
func children(_ e:AXUIElement)->[AXUIElement] {
    var values=[AXUIElement]()
    for k in ["AXVisibleChildren","AXChildren","AXWindows","AXMenuBar","AXExtrasMenuBar"] {
        if let v=a(e,k) {
            if let nodes=v as? [AXUIElement] {values.append(contentsOf:nodes.prefix(60))}
            else if CFGetTypeID(v)==AXUIElementGetTypeID(){values.append(v as! AXUIElement)}
        }
    }
    return values
}
var count=0,seen=Set<CFHashCode>(),candidates=[AXUIElement]()
let args=CommandLine.arguments
let mode=args.count>1 ? args[1]:"scan"
func visit(_ e:AXUIElement,_ depth:Int){
    guard depth<10,count<450,seen.insert(CFHash(e)).inserted else{return}
    count += 1
    let role=s(e,"AXRole"),label=s(e,"AXTitle"),desc=s(e,"AXDescription"),identifier=s(e,"AXIdentifier")
    let v=a(e,"AXValue")
    let value=(v as? String).map{String($0.prefix(180))} ?? (v as? NSNumber).map{$0.stringValue} ?? (v.map{CFGetTypeID($0)==CFDataGetTypeID() ? "<data>":"<other>"} ?? "")
    var actions:CFArray?
    _ = AXUIElementCopyActionNames(e,&actions)
    let acts=actions as? [String] ?? []
    var pos=DarwinBoolean(false),sizeSet=DarwinBoolean(false)
    let posCode=AXUIElementIsAttributeSettable(e,"AXPosition" as CFString,&pos)
    let sizeCode=AXUIElementIsAttributeSettable(e,"AXSize" as CFString,&sizeSet)
    print(String(repeating:"  ",count:depth),"role=\(role) title=\(label) desc=\(desc) id=\(identifier) value=\(value) frame=\(frame(e)?.debugDescription ?? "-") actions=\(acts) posSettable=\(posCode == .success && pos.boolValue) sizeSettable=\(sizeCode == .success && sizeSet.boolValue)")
    let all=[label,desc,identifier].joined(separator:" ").lowercased()
    if acts.contains("AXPress"),role=="AXMenuBarItem",all.contains("now playing"){candidates.append(e)}
    if mode=="control",acts.contains("AXPress"),role=="AXMenuBarItem",all.contains("control center"){candidates.append(e)}
    if mode=="tile",acts.contains("AXPress"),all.contains("now playing"),role != "AXMenuBarItem"{candidates.append(e)}
    for c in children(e){visit(c,depth+1)}
}
print("AX trusted=\(AXIsProcessTrusted())")
guard AXIsProcessTrusted() else{exit(3)}
let apps=NSWorkspace.shared.runningApplications.filter{["com.apple.controlcenter","com.apple.MenuBarAgent","com.apple.menuextra.nowplaying"].contains($0.bundleIdentifier ?? "")}
for app in apps {
    print("APP",app.bundleIdentifier ?? "-",app.processIdentifier)
    let e=AXUIElementCreateApplication(app.processIdentifier)
    AXUIElementSetMessagingTimeout(e,0.3)
    visit(e,0)
}
if mode != "scan" {
    if let candidate=candidates.first {
        if mode=="clickNow",let rect=frame(candidate),rect.width>0,rect.height>0 {
            let p=CGPoint(x:rect.midX,y:rect.midY)
            CGEvent(mouseEventSource:nil,mouseType:.leftMouseDown,mouseCursorPosition:p,mouseButton:.left)?.post(tap:.cghidEventTap)
            CGEvent(mouseEventSource:nil,mouseType:.leftMouseUp,mouseCursorPosition:p,mouseButton:.left)?.post(tap:.cghidEventTap)
            print("PRESS hosted physical-click fixture")
        } else {print("PRESS",AXUIElementPerformAction(candidate,"AXPress" as CFString).rawValue)}
    }
    else{print("UNVERIFIED no matching visible accessible menu control")}
}
