import Foundation

@main struct Tests {
    static func main() {
        for scale: CGFloat in [1,2] {
            for dx: CGFloat in [20, 75, 186, 239, 511, 607] {
                var a = Alignment()
                var step = Alignment.Step.wait
                for _ in 0..<12 {
                    let segments = ceil(a.space / 190)
                    let x = 960 + dx - a.space - segments * 4
                    step = a.update(x: x, target:960,width:1920,scale:scale)
                    if step == .centered {break}
                }
                precondition(step == .centered)
            }
        }
        var stationary = Alignment()
        for _ in 1...3 {
            _ = stationary.update(x:1600,target:960,width:1920,scale:2)
        }
        precondition(stationary.update(x:1600,target:960,width:1920,scale:2) == .unsupported)
        var reversed = Alignment()
        _ = reversed.update(x:1400,target:960,width:1920,scale:1)
        precondition(reversed.update(x:1442,target:960,width:1920,scale:1) == .unsupported)
        var good = Alignment()
        precondition(good.update(x:960,target:960,width:1920,scale:2) == .wait)
        precondition(good.update(x:960,target:960,width:1920,scale:2) == .centered)
        let bounds = CGRect(x:-1920,y:40,width:1920,height:1080)
        typealias Item = MenuSample.Item
        let now = Item(id:"live-activity-pill-com.apple.MediaRemoteUIService",box:.init(x:-410,y:43,width:60,height:24))
        let timer = Item(id:"live-activity-pill-com.apple.mobiletimer",box:.init(x:-348,y:43,width:52,height:24))
        let sound = Item(id:"com.apple.menuextra.sound",box:.init(x:-100,y:43,width:20,height:24))
        let userIcon = Item(id:"",box:.init(x:-180,y:43,width:30,height:24))
        let icons = [sound,userIcon]
        let original = MenuSample([now,timer]+icons,bounds:bounds)
        precondition(original.valid && original.group?.midX == -353 && original.count == 2)
        precondition(original.neighbors.count == 2)
        let moved = [now,timer].map{Item(id:$0.id,box:$0.box.offsetBy(dx:-607,dy:0))}
        let probe = MenuSample(moved+icons,bounds:bounds)
        precondition(probe.group?.midX == -960 && probe.keptNeighbors(from:original))
        precondition(!MenuSample(moved+[sound],bounds:bounds).keptNeighbors(from:original))
        let displaced = Item(id:sound.id,box:sound.box.offsetBy(dx:-32,dy:0))
        precondition(!MenuSample(moved+[displaced,userIcon],bounds:bounds).keptNeighbors(from:original))
        let split = Item(id:timer.id,box:.init(x:-262,y:43,width:52,height:24))
        let between = Item(id:"com.apple.menuextra.clock",box:.init(x:-320,y:43,width:32,height:24))
        precondition(!MenuSample([now,between,split],bounds:bounds).valid)
        precondition(MenuSample(icons,bounds:bounds).group == nil)
        precondition(MenuSample([now],bounds:bounds).group?.midX == -380)
        precondition(MenuSample([timer],bounds:bounds).group?.midX == -322)
        precondition(MenuSample([now],bounds:.init(x:0,y:0,width:1920,height:1080)).group == nil)
        let share = Item(id:"av-module-pill-id",box:.init(x:-283,y:43,width:46,height:24))
        let share2 = Item(id:share.id,box:share.box.offsetBy(dx:-607,dy:0))
        let indicator = Item(id:"live-activity-pill-com.apple.accessibility.AXVisualSupportAgent",box:share.box)
        precondition(MenuSample([indicator]+icons,bounds:bounds).group == nil)
        let before = MenuSample([now,timer,share]+icons,bounds:bounds)
        let after = MenuSample(moved+[share2]+icons,bounds:bounds)
        precondition(after.group?.midX == -960 && after.keptNeighbors(from:before))
        precondition(!probe.keptNeighbors(from:before))
        precondition(!MenuSample(moved+[share2,displaced,userIcon],bounds:bounds).keptNeighbors(from:before))
        for base: CGFloat in [1360.5,1363.5,1422.5,1425.5] {
            var a = Alignment()
            var segments:CGFloat = 1
            for extra:CGFloat in [0,62,59,3,0] {
                var done = false
                for _ in 0..<18 {
                    let reserved = a.space == 0 ? 0 : ceil(a.space) + 16 * segments
                    let x = base + extra - reserved
                    let step = a.update(x:x,target:960,width:1920,scale:2)
                    if step == .centered {
                        precondition(abs(x-960)<=0.5)
                        done = true
                        break
                    }
                    if segments == 1 {segments = max(1,ceil(a.space/190))}
                }
                precondition(done)
            }
        }

        let screen = CGRect(x:0,y:0,width:1920,height:1080)
        let anchor = QuotaAnchor.estimated(centerX:960.5,appKitScreen:screen,quartzScreen:screen,menuHeight:30)
        precondition(anchor == CGRect(x:931,y:3,width:59,height:24))
        precondition(QuotaAnchor.estimated(centerX:970,appKitScreen:screen,quartzScreen:screen,menuHeight:30) == nil)
        precondition(QuotaAnchor.estimated(centerX:960,appKitScreen:screen,quartzScreen:screen,menuHeight:0) == nil)
        let other = CGRect(x:0,y:0,width:2560,height:1440)
        precondition(QuotaAnchor.estimated(centerX:1280,appKitScreen:other,quartzScreen:other,menuHeight:30) == nil)
        let popup = QuotaAnchor.estimatedPopup(anchor:anchor!,display:screen)
        let quota = MusicPopupPlacement.quotaBelow(popup:popup,display:screen)!
        precondition(quota.minY == 222 && quota.width == 306 && quota.height == 142)
        precondition(!quota.intersects(popup))
        let purpose = "Для измерения координат Live Activities и контроля положения остальных значков в строке меню."
        precondition(InstancePolicy.approved(version:"1.9",build:"10",name:"Island Center",executable:"IslandCenter",bundleID:InstancePolicy.id,purpose:purpose))
        precondition(InstancePolicy.approved(version:"1.10",build:"11",name:"Island Center",executable:"IslandCenter",bundleID:InstancePolicy.id,purpose:purpose))
        precondition(InstancePolicy.approved(version:"1.11",build:"12",name:"Island Center",executable:"IslandCenter",bundleID:InstancePolicy.id,purpose:purpose))
        precondition(InstancePolicy.approved(version:"1.12",build:"13",name:"Island Center",executable:"IslandCenter",bundleID:InstancePolicy.id,purpose:purpose))

        var gesture = QuotaPress()
        precondition(gesture.leftDown(anchor:true,armed:false,withinPanel:false) == .none)
        precondition(gesture.leftUp(anchor:true) == .open)
        precondition(gesture.leftDown(anchor:true,armed:true,withinPanel:false) == .close)
        precondition(gesture.leftUp(anchor:true) == .none)
        precondition(gesture.leftDown(anchor:true,armed:false,withinPanel:false) == .none)
        precondition(gesture.leftUp(anchor:false) == .none)
        precondition(gesture.leftDown(anchor:false,armed:true,withinPanel:true) == .none)
        precondition(gesture.leftUp(anchor:false) == .none)
        precondition(gesture.leftDown(anchor:false,armed:true,withinPanel:false) == .close)
        precondition(gesture.rightDown(armed:true,withinPanel:false) == .close)
        var lifetime = QuotaClick()
        let start = Date(timeIntervalSince1970:1000)
        lifetime.begin(start)
        precondition(lifetime.armed && lifetime.elapsed(start.addingTimeInterval(30)) == 30)
        lifetime.close()
        precondition(!lifetime.armed)

        var edge = ButtonEdgeFilter()
        precondition(edge.sample(true) == .none)
        precondition(edge.sample(false) == .none) // one-sample fluctuation
        precondition(edge.sample(true) == .none)
        precondition(edge.sample(true) == .down)
        precondition(edge.sample(true) == .none)
        precondition(edge.sample(false) == .none)
        precondition(edge.sample(true) == .none) // false bounce
        precondition(edge.sample(false) == .none)
        precondition(edge.sample(false) == .up)
        precondition(edge.sample(false) == .none)
        var held = ButtonEdgeFilter(initial:true)
        precondition(held.sample(true) == .none)
        precondition(held.sample(false) == .none)
        precondition(held.sample(false) == .up)
        let actualRect = CGRect(x:805,y:32,width:310,height:178)
        var stable = StablePopupGeometry()
        precondition(stable.observe(actualRect) == nil)
        precondition(stable.observe(actualRect.offsetBy(dx:1,dy:1)) == nil)
        precondition(stable.observe(actualRect) == actualRect)
        precondition(stable.observe(nil) == actualRect)
        precondition(stable.observe(actualRect.offsetBy(dx:55,dy:0)) == actualRect)
        let evidence = NativePopupEvidence(id:55,box:actualRect)
        precondition(evidence.stillVisible(in:[55:actualRect.offsetBy(dx:0,dy:1)]))
        precondition(!evidence.stillVisible(in:[56:actualRect]))
        precondition(!evidence.stillVisible(in:[:]))
        precondition(PopupHitRegion.contains(CGPoint(x:799,y:40),actual:actualRect,anchor:anchor!,display:screen))
        precondition(!PopupHitRegion.contains(CGPoint(x:700,y:50),actual:actualRect,anchor:anchor!,display:screen))
        let card = MusicPopupPlacement.quotaBelow(popup:actualRect,display:screen)!
        precondition(!PopupHitRegion.contains(CGPoint(x:card.midX,y:card.midY),actual:actualRect,anchor:anchor!,display:screen))
        precondition(!PopupHitRegion.contains(CGPoint(x:card.midX,y:card.minY+1),actual:actualRect,anchor:anchor!,display:screen))
        precondition(PopupHitRegion.contains(CGPoint(x:actualRect.midX,y:actualRect.midY),actual:actualRect,anchor:anchor!,display:screen))
        precondition(gesture.leftDown(anchor:false,armed:true,withinPanel:false) == .close)
        precondition(gesture.leftUp(anchor:false) == .none)
        print("PASS button edge debounce, geometry locks through disappearance, verified window ID and forgiving panel-edge hit test")
        print("PASS click opens only on release, repeat closes on press, no reopen on release, drag/outside/right dismissal and no expiry")
        print("PASS original Work display calibrated anchor, no unverified display selection, exact below placement and upgrade allowlist")
        print("PASS menu transitions, 16 pt insets, segment rounding, preserving AV, excluding protection indicator")
        print("PASS one/two activities, timer only, secondary screen, missing/moved/anonymous neighbors, rollback conditions")
        print("PASS 12 convergence cases, reverse and static menu item detection")
        CodexQuotaReader.selfTest()
        CodexQuotaReader.fixture(URL(fileURLWithPath:CommandLine.arguments[1]))
    }
}
