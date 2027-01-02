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
        let pill = CGRect(x:931,y:3,width:59,height:24)
        let actualLike = CGRect(x:810,y:36,width:300,height:168)
        let expectedQuota = CGRect(x:810,y:212,width:300,height:142)
        precondition(MusicPopupPlacement.select(pill:pill,candidates:[],display:screen) == nil)
        precondition(MusicPopupPlacement.select(pill:pill,candidates:[pill],display:screen) == nil)
        precondition(MusicPopupPlacement.select(pill:pill,candidates:[actualLike],display:screen) == actualLike)
        precondition(MusicPopupPlacement.select(pill:pill,candidates:[actualLike,actualLike.offsetBy(dx:1,dy:1)],display:screen) == actualLike)
        precondition(MusicPopupPlacement.select(pill:pill,candidates:[actualLike,actualLike.insetBy(dx:0,dy:-10)],display:screen) == nil)
        precondition(MusicPopupPlacement.select(pill:pill,candidates:[actualLike.offsetBy(dx:400,dy:0)],display:screen) == nil)
        precondition(MusicPopupPlacement.select(pill:pill,candidates:[actualLike.offsetBy(dx:0,dy:90)],display:screen) == nil)
        precondition(MusicPopupPlacement.quotaBelow(popup:actualLike,display:screen) == expectedQuota)
        precondition(MusicPopupPlacement.quotaBelow(popup:actualLike.offsetBy(dx:0,dy:820),display:screen) == nil)
        precondition(!actualLike.intersects(expectedQuota) && actualLike.midX == expectedQuota.midX)
        let offsetScreen = screen.offsetBy(dx:-1920,dy:40)
        let offsetPopup = actualLike.offsetBy(dx:-1920,dy:40)
        precondition(MusicPopupPlacement.select(pill:pill.offsetBy(dx:-1920,dy:40),candidates:[offsetPopup],display:offsetScreen) == offsetPopup)
        precondition(MusicPopupPlacement.quotaBelow(popup:offsetPopup,display:offsetScreen) == expectedQuota.offsetBy(dx:-1920,dy:40))

        let nowTime = Date(timeIntervalSince1970:100)
        var click = PopupClickState()
        precondition(!click.estimateAllowed(now:nowTime,enabled:true,actualWasSeen:false))
        click.click(anchor:false,withinPanel:false,now:nowTime)
        precondition(!click.armed)
        click.click(anchor:true,withinPanel:false,now:nowTime)
        precondition(click.armed && !click.estimateAllowed(now:nowTime,enabled:true,actualWasSeen:false))
        precondition(click.estimateAllowed(now:nowTime.addingTimeInterval(0.3),enabled:true,actualWasSeen:false))
        precondition(!click.estimateAllowed(now:nowTime.addingTimeInterval(0.3),enabled:false,actualWasSeen:false))
        precondition(!click.estimateAllowed(now:nowTime.addingTimeInterval(0.3),enabled:true,actualWasSeen:true))
        click.click(anchor:false,withinPanel:true,now:nowTime)
        precondition(click.armed)
        click.click(anchor:false,withinPanel:false,now:nowTime)
        precondition(!click.armed)
        click.click(anchor:true,withinPanel:false,now:nowTime)
        click.click(anchor:true,withinPanel:false,now:nowTime)
        precondition(!click.armed)
        click.click(anchor:true,withinPanel:false,now:nowTime)
        precondition(!click.estimateAllowed(now:nowTime.addingTimeInterval(12),enabled:true,actualWasSeen:false))

        var dedupe = MousePressDeduper()
        precondition(dedupe.accept(point:CGPoint(x:960,y:15),left:true,now:nowTime))
        precondition(!dedupe.accept(point:CGPoint(x:961,y:15),left:true,now:nowTime.addingTimeInterval(0.03)))
        precondition(dedupe.accept(point:CGPoint(x:960,y:15),left:true,now:nowTime.addingTimeInterval(0.2)))
        precondition(dedupe.accept(point:CGPoint(x:960,y:15),left:false,now:nowTime.addingTimeInterval(0.21)))
        let appFrame = CGRect(x:-1920,y:100,width:1920,height:1080)
        let quartzFrame = CGRect(x:-2560,y:40,width:2560,height:1440)
        let q = DisplayConversion.quartzPoint(CGPoint(x:-960,y:1165),appKit:appFrame,quartz:quartzFrame)
        precondition(abs(q.x+1280)<0.001 && abs(q.y-60)<0.001)
        let qq = DisplayConversion.appKitRect(CGRect(x:q.x-40,y:q.y,width:80,height:32),appKit:appFrame,quartz:quartzFrame)
        precondition(abs(qq.midX+960)<0.001 && abs(qq.maxY-1165)<0.001 && abs(qq.width-60)<0.001)

        let purpose = "Для измерения координат Live Activities и контроля положения остальных значков в строке меню."
        for (v,b) in [("1.3","4"),("1.4","5"),("1.5","6"),("1.6","7"),("1.7","8"),("1.8","9")] {
            precondition(InstancePolicy.approved(version:v,build:b,name:"Island Center",executable:"IslandCenter",bundleID:InstancePolicy.id,purpose:purpose))
        }
        precondition(!InstancePolicy.approved(version:"1.9",build:"10",name:"Island Center",executable:"IslandCenter",bundleID:InstancePolicy.id,purpose:purpose))
        precondition(!InstancePolicy.approved(version:"1.3",build:"99",name:"Island Center",executable:"IslandCenter",bundleID:InstancePolicy.id,purpose:purpose))
        precondition(!InstancePolicy.approved(version:"1.3",build:"4",name:"Island Center",executable:"Other",bundleID:InstancePolicy.id,purpose:purpose))
        precondition(!InstancePolicy.approved(version:"1.3",build:"4",name:"Island Center",executable:"IslandCenter",bundleID:"other.app",purpose:purpose))
        precondition(!InstancePolicy.approved(version:"1.3",build:"4",name:"Island Center",executable:"IslandCenter",bundleID:InstancePolicy.id,purpose:"Other"))
        precondition(PermissionAttempt.shouldAutoRequest(trusted:false,identity:"signed-a",attempted:nil))
        precondition(!PermissionAttempt.shouldAutoRequest(trusted:false,identity:"signed-a",attempted:"signed-a"))
        precondition(PermissionAttempt.shouldAutoRequest(trusted:false,identity:"signed-b",attempted:"signed-a"))
        precondition(!PermissionAttempt.shouldAutoRequest(trusted:true,identity:"signed-b",attempted:nil))
        print("PASS permission policy: once per code identity, no prompt when granted, new signature may request once")
        print("PASS upgrade allowlist: exact six previous builds; newer, wrong build, executable, identifier and purpose rejected")
        print("PASS coordinate scaling and duplicate global/poll handling")
        print("PASS exact anchor click, outside close, inside keep, repeated click, bounded approximate fallback")
        print("PASS popup-only visibility, exact below placement, ambiguity, wrong location, insufficient room and offset display")
        print("PASS menu transitions, 16 pt insets, segment rounding, preserving AV, excluding protection indicator")
        print("PASS one/two activities, timer only, secondary screen, missing/moved/anonymous neighbors, rollback conditions")
        print("PASS 12 convergence cases, reverse and static menu item detection")
        CodexQuotaReader.selfTest()
        CodexQuotaReader.fixture(URL(fileURLWithPath:CommandLine.arguments[1]))
    }
}
