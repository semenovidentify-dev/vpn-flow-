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
    // Only explicit identity metadata from the system banner or its visible
    // app-icon/header elements may resolve a real installed application. Never
    // infer the app from sender/body text or substring-search the installed list.
    private static func resolveBundle(identifiers:Set<String>,labels:Set<String>)->String? {
        func installed(_ id:String)->Bool {
            guard id.count<=160,id.range(of:"^[A-Za-z0-9-]+(?:\\.[A-Za-z0-9-]+)+$",options:.regularExpression) != nil,
                  id != centerID,let url=NSWorkspace.shared.urlForApplication(withBundleIdentifier:id),
                  Bundle(url:url)?.bundleIdentifier==id else{return false}
            return true
        }
        let direct=Set(identifiers.flatMap{ value -> [String] in
            let prefix=value.split(whereSeparator:{":/|".contains($0)}).first.map(String.init) ?? ""
            return [value,prefix].filter(installed)
        })
        if direct.count==1{return direct.first}
        if direct.count>1{return nil}
        let clean=Set(labels.map{cleansed($0).folding(options:[.caseInsensitive],locale:.current)})
        let matched=Set(NSWorkspace.shared.runningApplications.compactMap{ app -> String? in
            guard app.activationPolicy == .regular,let name=app.localizedName,let id=app.bundleIdentifier,
                  clean.contains(cleansed(name).folding(options:[.caseInsensitive],locale:.current)),installed(id) else{return nil}
            return id
        })
        return matched.count==1 ? matched.first:nil
    }
    private static func sourceMetadata(_ root:AXUIElement,textFields:[String],explicitHeader:String?,deadline:Date)->(String?,Data?) {
        var identifiers=Set<String>(),labels=Set<String>(),avatar:Data?
        if let header=explicitHeader,!header.isEmpty{labels.insert(header)}
        let rootID=string(root,kAXIdentifierAttribute as String)
        if !rootID.isEmpty {identifiers.insert(rootID)}
        // A window title distinct from all visible sender/body fields may be
        // the source app. Exact installed/running app name matching still applies.
        let rootRole=string(root,kAXRoleAttribute as String),rootSubrole=string(root,kAXSubroleAttribute as String)
        if rootRole==kAXWindowRole as String || rootSubrole=="AXNotificationCenterBannerWindow" {
            let title=cleansed(string(root,kAXTitleAttribute as String))
            if !title.isEmpty && !textFields.map(cleansed).contains(title){labels.insert(title)}
        }
        var budget=40
        func walk(_ node:AXUIElement,_ depth:Int){
            guard budget>0,depth<8,Date()<deadline else{return};budget-=1
            if (attribute(node,"AXHidden") as? Bool)==true {return}
            let role=string(node,kAXRoleAttribute as String)
            let subrole=string(node,kAXSubroleAttribute as String)
            let id=string(node,kAXIdentifierAttribute as String)
            let semantic=(id+" "+subrole).lowercased()
            let image=role==kAXImageRole as String
            let appHeader=["AXNotificationCenterAppName","AXNotificationCenterApplicationName","AXNotificationCenterApplicationIcon","AXNotificationCenterAppIcon"].contains(subrole)
            let appIcon=appHeader || ["app-icon","application-icon","appicon","applicationicon","app-name","appname","application-name","applicationname","app-badge","application-badge","appbadge","applicationbadge"].contains(where:{semantic.contains($0)})
            if (image||appIcon)&&visible(node) {
                if appIcon && !id.isEmpty {identifiers.insert(id)}
                let title=string(node,kAXTitleAttribute as String)
                let description=string(node,kAXDescriptionAttribute as String)
                // Only a semantically identified app badge/header provides a
                // name. A sender/avatar label is not an application identity.
                if appIcon {
                    if !title.isEmpty {labels.insert(title)}
                    if !description.isEmpty {labels.insert(description)}
                    let value=string(node,kAXValueAttribute as String)
                    if !value.isEmpty {labels.insert(value)}
                }
                // A sender image is used only if AX actually exposes encoded
                // pixels for an explicitly identified avatar element. No URLs,
                // screen capture, guessed avatars or private database.
                if image,avatar==nil,["avatar","sender-image","profile-picture","contact-image"].contains(where:{semantic.contains($0)}),
                   let data=attribute(node,kAXValueAttribute as String) as? Data,
                   data.count<=262144,
                   (data.starts(with:[0xff,0xd8,0xff]) || data.starts(with:[137,80,78,71,13,10,26,10])),
                   CoverArt.image(data) != nil {avatar=data}
                return
            }
            for child in children(node){walk(child,depth+1)}
        }
        walk(root,0)
        return (resolveBundle(identifiers:identifiers,labels:labels),avatar)
    }
    static func scan(previous:Set<String>=[])->[(String,String,String?,Data?)] {
        guard AXIsProcessTrusted(), let process=NSRunningApplication.runningApplications(withBundleIdentifier:centerID).first,
              let windows=CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]],
              windows.contains(where:{($0[kCGWindowOwnerPID as String] as? NSNumber)?.int32Value==process.processIdentifier}) else{return []}
        let application=AXUIElementCreateApplication(process.processIdentifier)
        AXUIElementSetMessagingTimeout(application,0.12)
        guard let roots=attribute(application,kAXWindowsAttribute as String) as? [AXUIElement] else{return []}
        let deadline=Date().addingTimeInterval(0.45)
        var budget=100, result=[(String,String,String?,Data?)]()
        func collect(_ node:AXUIElement,_ depth:Int,_ fields:inout [String],_ named:inout [String:String]) {
            guard budget>0,depth<9,Date()<deadline,fields.count<8 else{return};budget-=1
            if (attribute(node,"AXHidden") as? Bool)==true {return}
            if string(node,kAXRoleAttribute as String)==kAXStaticTextRole as String, visible(node) {
                let v=string(node,kAXValueAttribute as String)
                let t=cleansed(v.isEmpty ? string(node,kAXTitleAttribute as String):v)
                if !t.isEmpty && !fields.contains(t) {fields.append(t)}
                let id=string(node,kAXIdentifierAttribute as String).lowercased()
                if ["header","title","subtitle","body"].contains(id),!t.isEmpty,named[id]==nil {named[id]=t}
                return
            }
            for child in children(node){collect(child,depth+1,&fields,&named)}
        }
        func inspect(_ node:AXUIElement,_ depth:Int) {
            guard budget>0,depth<9,Date()<deadline,result.count<3 else{return};budget-=1
            let role=string(node,kAXSubroleAttribute as String)
            // Do not descend into known historical-list or widget surfaces.
            if ["AXNotificationCenterNotification","AXNotificationCenterWidget","AXNotificationCenterList","AXNotificationCenterAlertStack"].contains(role) {return}
            if bannerSubrole(role) {
                guard visible(node),let bounds=frame(node),bounds.height<500,bounds.width<1000 else{return}
                var fields=[String](),named=[String:String]();collect(node,0,&fields,&named)
                guard fields.count>=2 else{return}
                // On OS versions exposing explicit header/title/body semantics,
                // preserve them instead of misreading an app header as sender.
                // Otherwise keep the prior working text-only fallback.
                let explicit = named["header"] != nil && named["title"] != nil && (named["body"] != nil || named["subtitle"] != nil)
                let name = explicit ? named["title"]! : fields[0]
                let detail=String((explicit ? [named["subtitle"],named["body"]].compactMap{$0}.joined(separator:" · ") : fields.dropFirst().joined(separator:" · ")).prefix(350))
                // Text collection remains the original path and has priority.
                // Do not repeatedly traverse metadata for an unchanged banner.
                let (bundle,avatar):(String?,Data?)=previous.contains(name+"\n"+detail) ? (nil,nil) : sourceMetadata(node,textFields:fields,explicitHeader:explicit ? named["header"]:nil,deadline:min(deadline,Date().addingTimeInterval(0.18)))
                result.append((name,detail,bundle,avatar));return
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
            let existing=self.last
            let values=Self.scan(previous:existing)
            let keys=Set(values.map{$0.0+"\n"+$0.1})
            self.last=keys
            if !self.initialized {self.initialized=true;return} // no history replay
            for (name,body,bundle,avatar) in values where !existing.contains(name+"\n"+body) {
                // In-memory only; no logs, network, or disk writes.
                DispatchQueue.main.async{[weak self] in
                    guard let self,self.generation==id,self.timer != nil,AXIsProcessTrusted() else{return}
                    receive(IslandEvent(kind:.banner,title:name,detail:body,bundle:bundle,senderAvatarData:avatar))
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
        precondition(resolveBundle(identifiers:["unknown-not-an-app"],labels:["Arbitrary message sender xyz"])==nil)
        print("PASS banner opt-in classification and bounded text (fixture, not live OS delivery)")
    }
}
