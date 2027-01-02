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
        let native = CGRect(x:931,y:3,width:59,height:24)
        let space = CGRect(x:998,y:0,width:420,height:30)
        let initialPair = SideBySide.layout(native:native,companions:[],neighbors:[],ownSpace:space,display:screen)
        precondition(initialPair.fits && abs(initialPair.targetNativeMid-873.0) < 0.001)
        let shift = initialPair.targetNativeMid-native.midX
        let aligned = SideBySide.layout(native:native.offsetBy(dx:shift,dy:0),companions:[],neighbors:[],ownSpace:space.offsetBy(dx:shift,dy:0),display:screen)
        precondition(aligned.fits && abs(aligned.combinedMid-screen.midX)<0.001)
        precondition(aligned.quota.minX >= native.offsetBy(dx:shift,dy:0).maxX+6)
        let companion = CGRect(x:998,y:3,width:54,height:24)
        let avSpace = CGRect(x:1060,y:0,width:420,height:30)
        let avPair = SideBySide.layout(native:native,companions:[companion],neighbors:[],ownSpace:avSpace,display:screen)
        precondition(avPair.fits && !avPair.quota.intersects(companion))
        let shiftAV = avPair.targetNativeMid-native.midX
        let avAligned = SideBySide.layout(native:native.offsetBy(dx:shiftAV,dy:0),companions:[companion.offsetBy(dx:shiftAV,dy:0)],neighbors:[],ownSpace:avSpace.offsetBy(dx:shiftAV,dy:0),display:screen)
        precondition(avAligned.fits && abs(avAligned.combinedMid-screen.midX)<0.001)
        let leftPrivacy = CGRect(x:870,y:3,width:55,height:24)
        let leftPair = SideBySide.layout(native:native,companions:[leftPrivacy],neighbors:[],ownSpace:space,display:screen)
        let dxLeft = leftPair.targetNativeMid-native.midX
        let leftAligned = SideBySide.layout(native:native.offsetBy(dx:dxLeft,dy:0),companions:[leftPrivacy.offsetBy(dx:dxLeft,dy:0)],neighbors:[],ownSpace:space.offsetBy(dx:dxLeft,dy:0),display:screen)
        precondition(leftAligned.fits && abs(leftAligned.combinedMid-screen.midX)<0.001)
        // Removing the private pill must update the target, not retain its width.
        let withoutPrivacy = SideBySide.layout(native:native.offsetBy(dx:dxLeft,dy:0),companions:[],neighbors:[],ownSpace:space.offsetBy(dx:dxLeft,dy:0),display:screen)
        precondition(abs(withoutPrivacy.targetNativeMid-leftAligned.targetNativeMid) > 20)
        precondition(!SideBySide.layout(native:native,companions:[],neighbors:[initialPair.quota],ownSpace:space,display:screen).fits)
        precondition(!SideBySide.layout(native:native,companions:[],neighbors:[],ownSpace:space.insetBy(dx:165,dy:0),display:screen).fits)
        precondition(!SideBySide.layout(native:native,companions:[],neighbors:[],ownSpace:nil,display:screen).fits)
        precondition(!SideBySide.layout(native:native,companions:[CGRect(x:1120,y:3,width:30,height:24)],neighbors:[],ownSpace:space,display:screen).fits)
        for width: CGFloat in [59,112,210] {
          for cx: CGFloat in [960,1280] {
            for offset: CGFloat in [-1920,0] {
            let display = CGRect(x:offset,y:0,width:cx*2,height:1080)
            let n = CGRect(x:offset+cx-width/2,y:3,width:width,height:24)
            let own = CGRect(x:n.maxX+8,y:0,width:420,height:30)
            let one = SideBySide.layout(native:n,companions:[],neighbors:[],ownSpace:own,display:display)
            let dx = one.targetNativeMid-n.midX
            let pair = SideBySide.layout(native:n.offsetBy(dx:dx,dy:0),companions:[],neighbors:[],ownSpace:own.offsetBy(dx:dx,dy:0),display:display)
            precondition(pair.fits && abs(pair.combinedMid-display.midX)<0.001)
            }
          }
        }
        print("PASS side by side alignment: real 59 pt native pill, protected indicator, collision and space checks, 12 screen/group combinations")
        print("PASS menu transitions, 16 pt insets, segment rounding, preserving AV, excluding protection indicator")
        print("PASS one/two activities, timer only, secondary screen, missing/moved/anonymous neighbors, rollback conditions")
        print("PASS 12 convergence cases, reverse and static menu item detection")
        CodexQuotaReader.selfTest()
        CodexQuotaReader.fixture(URL(fileURLWithPath:CommandLine.arguments[1]))
    }
}
