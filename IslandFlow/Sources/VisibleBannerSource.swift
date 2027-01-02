import AppKit
import ApplicationServices
import CoreGraphics

// Explicit opt-in; disabled by default. Only read an already visible notification
// surface using documented AX calls, never the private notification database,
// history, screen recording, other apps, or the Notification Center list.
final class VisibleBannerSource: IslandEventSource {
    private let worker = DispatchQueue(label:"IslandFlow.visible-banners",qos:.utility)
    private var timer: DispatchSourceTimer?
    private var generation=UUID()
    private var last = Set<String>() // worker only; reset on disconnect
    private var initialized=false
    private static let centerID="com.apple.notificationcenterui"

    static func bannerSubrole(_ role:String)->Bool {
        ["AXNotificationCenterBanner","AXNotificationCenterAlert","AXNotificationCenterBannerWindow"].contains(role)
    }
    static func cleansed(_ value:String)->String {
        String(value.components(separatedBy:.controlCharacters).joined(separator:" ").trimmingCharacters(in:.whitespacesAndNewlines).prefix(250))
    }
    private static func attribute(_ e:AXUIElement,_ name:String)->CFTypeRef? {
        var v:CFTypeRef?
        return AXUIElementCopyAttributeValue(e,name as CFString,&v) == .success ? v : nil
    }
    private static func string(_ e:AXUIElement,_ name:String)->String {
        attribute(e,name) as? String ?? ""
    }
    private static func children(_ e:AXUIElement)->[AXUIElement] {
        let c=attribute(e,kAXVisibleChildrenAttribute as String) as? [AXUIElement]
        return Array((c ?? (attribute(e,kAXChildrenAttribute as String) as? [AXUIElement] ?? [])).prefix(32))
    }
    // Require a genuine visible frame. Unknown structures fail closed.
    private static func frame(_ e:AXUIElement)->CGRect? {
        guard let p=attribute(e,kAXPositionAttribute as String),let s=attribute(e,kAXSizeAttribute as String),
              CFGetTypeID(p)==AXValueGetTypeID(),CFGetTypeID(s)==AXValueGetTypeID() else{return nil}
        var point=CGPoint.zero,size=CGSize.zero
        guard AXValueGetValue(p as! AXValue,.cgPoint,&point), AXValueGetValue(s as! AXValue,.cgSize,&size),
              size.width>0,size.height>0,point.x.isFinite,point.y.isFinite,size.width.isFinite,size.height.isFinite else{return nil}
        return CGRect(origin:point,size:size)
    }
    private static func visible(_ e:AXUIElement)->Bool {
        if (attribute(e,"AXHidden") as? Bool)==true {return false}
        guard let rect=frame(e) else{return false}
        // Screen coordinates are from the same API as the visible-window list.
        var displays=[CGDirectDisplayID](repeating:0,count:16),count:UInt32=0
        guard CGGetActiveDisplayList(16,&displays,&count) == .success else{return false}
        return displays.prefix(Int(count)).contains{CGDisplayBounds($0).intersects(rect)}
    }
    static func scan()->[(String,String)] {
        guard AXIsProcessTrusted(), let process=NSRunningApplication.runningApplications(withBundleIdentifier:centerID).first,
              let windows=CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]],
              windows.contains(where:{($0[kCGWindowOwnerPID as String] as? NSNumber)?.int32Value==process.processIdentifier}) else{return []}
        let application=AXUIElementCreateApplication(process.processIdentifier)
        AXUIElementSetMessagingTimeout(application,0.12)
        guard let roots=attribute(application,kAXWindowsAttribute as String) as? [AXUIElement] else{return []}
        let deadline=Date().addingTimeInterval(0.35)
        var budget=100, result=[(String,String)]()
        func collect(_ node:AXUIElement,_ depth:Int,_ fields:inout [String]) {
            guard budget>0,depth<9,Date()<deadline,fields.count<4 else{return};budget-=1
            if (attribute(node,"AXHidden") as? Bool)==true {return}
            if string(node,kAXRoleAttribute as String)==kAXStaticTextRole as String, visible(node) {
                let v=string(node,kAXValueAttribute as String)
                let t=cleansed(v.isEmpty ? string(node,kAXTitleAttribute as String):v)
                if !t.isEmpty && !fields.contains(t) {fields.append(t)}
                return
            }
            for child in children(node){collect(child,depth+1,&fields)}
        }
        func inspect(_ node:AXUIElement,_ depth:Int) {
            guard budget>0,depth<9,Date()<deadline,result.count<3 else{return};budget-=1
            let role=string(node,kAXSubroleAttribute as String)
            // Do not descend into known historical-list or widget surfaces.
            if ["AXNotificationCenterNotification","AXNotificationCenterWidget","AXNotificationCenterList","AXNotificationCenterAlertStack"].contains(role) {return}
            if bannerSubrole(role) {
                guard visible(node),let bounds=frame(node),bounds.height<500,bounds.width<1000 else{return}
                var fields=[String]();collect(node,0,&fields)
                guard fields.count>=2 else{return}
                let name=fields[0], detail=String(fields.dropFirst().joined(separator:" · ").prefix(350))
                result.append((name,detail));return
            }
            if (attribute(node,"AXHidden") as? Bool)==true {return}
            for child in children(node){inspect(child,depth+1)}
        }
        for root in roots.prefix(5) {
            let subrole=string(root,kAXSubroleAttribute as String)
            if ["AXSystemDialog","AXNotificationCenterBannerWindow","AXNotificationCenterBanner"].contains(subrole) {inspect(root,0)}
        }
        return result
    }
    func connect(_ receive:@escaping (IslandEvent)->Void){
        disconnect()
        let id=generation
        worker.async{[weak self] in self?.last=[];self?.initialized=false}
        let source=DispatchSource.makeTimerSource(queue:worker)
        source.schedule(deadline:.now()+1,repeating:1.25,leeway:.milliseconds(250))
        source.setEventHandler{[weak self] in
            guard let self else{return}
            let values=Self.scan()
            let existing=self.last
            let keys=Set(values.map{$0.0+"\n"+$0.1})
            self.last=keys
            if !self.initialized {self.initialized=true;return} // no history replay
            for (name,body) in values where !existing.contains(name+"\n"+body) {
                // In-memory only; no logs, network, or disk writes.
                DispatchQueue.main.async{[weak self] in
                    guard let self,self.generation==id,self.timer != nil,AXIsProcessTrusted() else{return}
                    receive(IslandEvent(kind:.banner,title:name,detail:body))
                }
            }
        }
        timer=source;source.resume()
    }
    func disconnect(){
        generation=UUID();timer?.cancel();timer=nil
        worker.async{[weak self] in self?.last=[];self?.initialized=false}
    }
    deinit{timer?.cancel()}
    static func selfTest(){
        precondition(bannerSubrole("AXNotificationCenterBanner"))
        precondition(bannerSubrole("AXNotificationCenterAlert"))
        precondition(!bannerSubrole("AXNotificationCenterNotification"))
        precondition(!bannerSubrole("AXNotificationCenterAlertStack"))
        precondition(cleansed(" A\nB ")=="A B")
        precondition(cleansed(String(repeating:"x",count:251)).count==250)
        print("PASS banner opt-in classification and bounded text (fixture, not live OS delivery)")
    }
}
