import Darwin
import Foundation
import CoreGraphics
import ApplicationServices
import AppKit

func windows(_ pid: Int, onlyPanel: Bool) -> [CGRect] {
    let list=CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]] ?? []
    return list.compactMap { w in
        guard (w[kCGWindowOwnerPID as String] as? NSNumber)?.intValue==pid,
          let b=w[kCGWindowBounds as String] as? [String:Any],
          let x=b["X"] as? NSNumber,let y=b["Y"] as? NSNumber,
          let width=b["Width"] as? NSNumber,let height=b["Height"] as? NSNumber,
          width.doubleValue>0,height.doubleValue>0,
          !onlyPanel || (width.doubleValue>=120 && height.doubleValue>=16) else {return nil}
        return CGRect(x:x.doubleValue,y:y.doubleValue,width:width.doubleValue,height:height.doubleValue)
    }
}
func info(_ pid: Int, onlyPanel: Bool) {
    for w in windows(pid,onlyPanel:onlyPanel) {print("\(w.origin.x) \(w.origin.y) \(w.width) \(w.height)")}
}
func event(_ type:CGEventType,_ point:CGPoint)->Bool {
    guard CGPreflightPostEventAccess(),let e=CGEvent(mouseEventSource:nil,mouseType:type,mouseCursorPosition:point,mouseButton:(type == .rightMouseDown || type == .rightMouseUp) ? .right : .left) else{return false}
    e.post(tap:.cghidEventTap);return true
}
func mouse(_ p:CGPoint,_ click:Bool)->Bool {
    guard event(.mouseMoved,p) else{return false}
    if click {usleep(70_000); guard event(.leftMouseDown,p) else{return false};usleep(70_000);guard event(.leftMouseUp,p) else{return false}}
    return true
}
func attr(_ e:AXUIElement,_ a:String)->CFTypeRef? {
    var v:CFTypeRef?;guard AXUIElementCopyAttributeValue(e,a as CFString,&v) == .success else{return nil};return v
}
func elem(_ v:CFTypeRef?)->AXUIElement? {
    guard let v,CFGetTypeID(v)==AXUIElementGetTypeID() else{return nil}
    return unsafeBitCast(v,to:AXUIElement.self)
}
func children(_ e:AXUIElement)->[AXUIElement] {attr(e,kAXChildrenAttribute as String) as? [AXUIElement] ?? []}
func findMenu(_ e:AXUIElement,_ wanted:String,_ depth:Int)->AXUIElement? {
    if depth<0{return nil}
    let title=attr(e,kAXTitleAttribute as String) as? String ?? ""
    if title==wanted{return e}
    for c in children(e) {if let found=findMenu(c,wanted,depth-1){return found}}
    return nil
}
func statusFrame(_ pid:Int)->CGRect? {
    windows(pid,onlyPanel:false).first(where:{$0.minY<5 && $0.height<=32 && $0.width<=60})
}
func statusAction(_ pid:Int,right:Bool)->Bool {
    guard let w=statusFrame(pid) else{print("No app-owned status anchor");info(pid,onlyPanel:false);return false}
    let point=CGPoint(x:w.midX,y:w.midY)
    guard event(.mouseMoved,point) else{return false}
    usleep(70_000)
    if right {
        guard event(.rightMouseDown,point) else{return false};usleep(70_000)
        return event(.rightMouseUp,point)
    }
    guard event(.leftMouseDown,point) else{return false};usleep(70_000)
    return event(.leftMouseUp,point)
}
func contextAction(_ pid:Int,_ title:String)->Bool {
    guard statusAction(pid,right:true) else{return false}
    let app=AXUIElementCreateApplication(pid_t(pid))
    if AXIsProcessTrusted(){for _ in 0..<15 {
        let extra=elem(attr(app,kAXExtrasMenuBarAttribute as String))
        let menu=findMenu(app,title,12) ?? extra.flatMap{findMenu($0,title,10)}
        if let menu,AXUIElementPerformAction(menu,kAXPressAction as CFString) == .success {print("AX context menu action: \(title)");return true}
        usleep(100_000)
    }}
    // Same exact app menu; if the runner hides its AX tree, report rather than assume.
    print("Could not identify menu item: \(title)")
    info(pid,onlyPanel:false)
    return false
}
let args=CommandLine.arguments
if args.count>=3 && args[1]=="window" {info(Int(args[2]) ?? -1,onlyPanel:true)}
else if args.count>=3 && args[1]=="all" {info(Int(args[2]) ?? -1,onlyPanel:false)}
else if args.count>=3 && args[1]=="front-dialog" {
    func dialog(_ e:AXUIElement,_ depth:Int)->AXUIElement? {
        guard depth>=0 else{return nil}
        let role=attr(e,kAXRoleAttribute as String) as? String ?? "",sub=attr(e,kAXSubroleAttribute as String) as? String ?? ""
        let title=attr(e,kAXTitleAttribute as String) as? String ?? ""
        if role=="AXDialog" || role=="AXSheet" || sub=="AXDialog" || (role=="AXWindow" && title.contains("Remove")) {return e}
        for c in children(e){if let d=dialog(c,depth-1){return d}}
        return nil
    }
    guard let front=NSWorkspace.shared.frontmostApplication else{exit(2)}
    let app=AXUIElementCreateApplication(front.processIdentifier)
    print("Front application: \(front.localizedName ?? "unknown")")
    guard let dlg=dialog(app,15),let button=findMenu(dlg,args[2],8),AXUIElementPerformAction(button,kAXPressAction as CFString) == .success else{exit(2)}
}
else if args.count>=4 && args[1]=="ax" {
    let app=AXUIElementCreateApplication(pid_t(Int(args[2]) ?? -1));var ok=false
    for _ in 0..<20 {if let e=findMenu(app,args[3],12),AXUIElementPerformAction(e,kAXPressAction as CFString) == .success {ok=true;break};usleep(100_000)}
    exit(ok ? 0 : 2)
}
else if args.count>=3 && args[1]=="status" {exit(statusAction(Int(args[2]) ?? -1,right:false) ? 0 : 2)}
else if args.count>=3 && args[1]=="status-frame" {if let w=statusFrame(Int(args[2]) ?? -1){print("\(w.minX) \(w.minY) \(w.width) \(w.height)")}}
else if args.count>=4 && args[1]=="context" {exit(contextAction(Int(args[2]) ?? -1,args[3]) ? 0 : 2)}
else if args.count==6 && args[1]=="drag" {
    let a=args.dropFirst(2).compactMap(Double.init)
    guard a.count==4 else{exit(2)}
    let start=CGPoint(x:a[0],y:a[1]),end=CGPoint(x:a[2],y:a[3])
    guard mouse(start,false) else{exit(3)};usleep(65000)
    guard event(.leftMouseDown,start) else{exit(4)}
    for i in 1...17 {
        usleep(17000)
        let t=Double(i)/17
        guard event(.leftMouseDragged,CGPoint(x:a[0]+(a[2]-a[0])*t,y:a[1]+(a[3]-a[1])*t)) else{exit(5)}
    }
    usleep(50000);guard event(.leftMouseUp,end) else{exit(6)}
}
else if args.count==4 && args[1]=="burst" {
    guard let x=Double(args[2]),let y=Double(args[3]) else{exit(3)}
    let p=CGPoint(x:x,y:y)
    guard mouse(p,false) else{exit(4)}
    for _ in 0..<8 {
        guard event(.leftMouseDown,p) else{exit(5)};usleep(25000)
        guard event(.leftMouseUp,p) else{exit(6)};usleep(78000)
    }
}
else if args.count>=2 && args[1]=="permissions" {print("screen_capture=\(CGPreflightScreenCaptureAccess()) events=\(CGPreflightPostEventAccess()) AX=\(AXIsProcessTrusted()) screen_points=\(NSScreen.main?.frame.debugDescription ?? "unknown") display_fps=\(NSScreen.main?.maximumFramesPerSecond ?? 0) reduce_transparency=\(NSWorkspace.shared.accessibilityDisplayShouldReduceTransparency) reduce_motion=\(NSWorkspace.shared.accessibilityDisplayShouldReduceMotion)")}
else if args.count>=4 && ["move","click"].contains(args[1]) {guard let x=Double(args[2]),let y=Double(args[3]) else{exit(3)};exit(mouse(CGPoint(x:x,y:y),args[1]=="click") ? 0 : 2)}

else if (args.count==4 || (args.count==5 && args[4]=="PlaylistFixture" && args[2]=="Music")) && args[1]=="consent" {
    guard ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted",
          ["Music","Spotify"].contains(args[2]),["allow","deny"].contains(args[3]) else {exit(2)}
    let wanted = args[3]=="allow" ? ["Allow"] : ["Don’t Allow","Don't Allow"]
    func flatten(_ e:AXUIElement,_ depth:Int)->[AXUIElement] {
        if depth<1{return [e]}
        return [e]+children(e).prefix(25).flatMap{flatten($0,depth-1)}
    }
    let list=CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]] ?? []
    for w in list {
        guard let pid=w[kCGWindowOwnerPID as String] as? Int32, let owner=w[kCGWindowOwnerName as String] as? String,
              let b=w[kCGWindowBounds as String] as? [String:Any], let width=b["Width"] as? Double,
              width>240,width<450 else {continue}
        print("Dialog owner \(owner) width \(width)")
        guard let bundle=NSRunningApplication(processIdentifier:pid)?.bundleIdentifier,bundle.hasPrefix("com.apple.") else {continue}
        let app=AXUIElementCreateApplication(pid)
        guard let windows=attr(app,kAXWindowsAttribute as String) as? [AXUIElement] else{continue}
        for window in windows {
            let all=flatten(window,7)
            let values=all.flatMap{ node in [kAXTitleAttribute,kAXValueAttribute,kAXDescriptionAttribute].compactMap{attr(node,$0 as String) as? String} }.joined(separator:" ")
            let target=args.count==5 ? values.contains("PlaylistFixture") : (values.contains("IslandFlow") || values.contains("Island Flow"))
            guard target,values.contains("control"),values.contains(args[2]) else{continue}
            let buttons=all.filter{node in (attr(node,kAXRoleAttribute as String) as? String)=="AXButton" && wanted.contains(attr(node,kAXTitleAttribute as String) as? String ?? "")}
            if buttons.count==1 && AXUIElementPerformAction(buttons[0], kAXPressAction as CFString) == .success {
                print("Normal UI action submitted for \(args[2]) \(args[3]), verify outcome in screenshot");exit(0)
            }
        }
    }
    exit(3)
}
else if args.count==3 && args[1]=="chrome-ui" {
    guard ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted",["Extensions","Island Flow"].contains(args[2]) else{exit(2)}
    let wanted=args[2]
    func button(_ e:AXUIElement,_ depth:Int)->AXUIElement? {
        guard depth>0 else{return nil}
        let role=attr(e,kAXRoleAttribute as String) as? String ?? ""
        if role=="AXWebArea" || role=="AXMenuBar"{return nil}
        if ["AXButton","AXMenuItem","AXPopUpButton"].contains(role){
            let data=[kAXTitleAttribute,kAXDescriptionAttribute,kAXHelpAttribute].compactMap{attr(e,$0 as String) as? String}
            if data.contains(where:{wanted=="Extensions" ? $0==wanted : $0.contains(wanted) || $0.contains("повторить подключение")}) {return e}
            if data.contains(where:{$0.localizedCaseInsensitiveContains("extension") || $0.contains("Island")}) {print(data)}
        }
        for c in children(e).prefix(40){if let found=button(c,depth-1){return found}}
        return nil
    }
    for a in NSWorkspace.shared.runningApplications where a.activationPolicy == .regular && (a.localizedName?.contains("Chrome") == true || a.localizedName=="Chromium"){
        print("Chrome surface \(a.localizedName ?? "?")")
        if let btn=button(AXUIElementCreateApplication(a.processIdentifier),19),AXUIElementPerformAction(btn,kAXPressAction as CFString) == .success{print("AXPress \(wanted)");exit(0)}
    }
    exit(2)
}
else if args.count==3 && args[1]=="extras" {
    guard ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted",let p=Int32(args[2]),NSRunningApplication(processIdentifier:p)?.bundleIdentifier=="media.semenov.islandflow" else{exit(2)}
    let app=AXUIElementCreateApplication(p)
    func status(_ e:AXUIElement,_ depth:Int)->Bool {
        if depth<1{return false}
        let role=attr(e,kAXRoleAttribute as String) as? String ?? ""
        let data=[kAXTitleAttribute,kAXDescriptionAttribute,kAXHelpAttribute].compactMap{attr(e,$0 as String) as? String}
        print(role,data)
        if role=="AXMenuBarItem" && data.contains(where:{$0.contains("Island Flow") || $0.contains("IslandFlow")}) {
            if AXUIElementPerformAction(e,kAXPressAction as CFString) == .success {return true}
            if let point=attr(e,kAXPositionAttribute as String),let size=attr(e,kAXSizeAttribute as String){
                var pos=CGPoint.zero,varSize=CGSize.zero
                if AXValueGetValue(point as! AXValue,.cgPoint,&pos),AXValueGetValue(size as! AXValue,.cgSize,&varSize),pos.y<10,varSize.width>0 {return mouse(CGPoint(x:pos.x+varSize.width/2,y:pos.y+varSize.height/2),true)}
            }
        }
        for c in children(e).prefix(10){if status(c,depth-1){return true}}
        return false
    }
    guard let extra=elem(attr(app,kAXExtrasMenuBarAttribute as String)),status(extra,4) else {exit(2)}
}
else if args.count==2 && args[1]=="spotify-open" {
    guard ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted" else{exit(2)}
    func visit(_ e:AXUIElement,_ depth:Int)->[AXUIElement] {
        if depth<1{return [e]}
        return [e]+children(e).prefix(18).flatMap{visit($0,depth-1)}
    }
    for a in NSWorkspace.shared.runningApplications where a.bundleIdentifier?.hasPrefix("com.apple.")==true {
        let app=AXUIElementCreateApplication(a.processIdentifier)
        guard let windows=attr(app,kAXWindowsAttribute as String) as? [AXUIElement] else{continue}
        for win in windows {
            let els=visit(win,6)
            let data=els.flatMap{e in [kAXTitleAttribute,kAXValueAttribute,kAXDescriptionAttribute].compactMap{attr(e,$0 as String) as? String}}.joined(separator:" ")
            guard data.contains("Spotify"),data.contains("downloaded from the Internet"),data.contains("sure you want to open") else{continue}
            let buttons=els.filter{ (attr($0,kAXRoleAttribute as String) as? String)=="AXButton" && (attr($0,kAXTitleAttribute as String) as? String)=="Open"}
            if buttons.count==1 && AXUIElementPerformAction(buttons[0], kAXPressAction as CFString) == .success{print("Confirmed standard Internet download prompt for assessed Spotify");exit(0)}
        }
    }
    print("No normal Spotify download prompt located");exit(3)
}
