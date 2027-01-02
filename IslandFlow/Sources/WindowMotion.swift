import AppKit
import QuartzCore

// Anchors are fractions of the movable span, in logical points. Both edges and
// the centre stay fixed while the content changes size or the display rescales.
struct FloatingAnchor: Codable, Equatable {
    let display:String
    let x,y:CGFloat
    init(_ frame:CGRect, in bounds:CGRect, display:String) {
        self.display=display
        func fraction(_ d:CGFloat,_ span:CGFloat)->CGFloat {
            guard span>0 else{return 0}
            return min(1,max(0,d/span))
        }
        x=fraction(frame.minX-bounds.minX,bounds.width-frame.width)
        y=fraction(frame.minY-bounds.minY,bounds.height-frame.height)
    }
    static func place(_ r:CGRect, in b:CGRect, snap:Bool=false)->CGRect {
        func pin(_ x:CGFloat,_ lo:CGFloat,_ hi:CGFloat)->CGFloat {
            let v=min(hi,max(lo,x))
            guard snap else{return v}
            if v-lo<=12{return lo}
            if hi-v<=12{return hi}
            let mid=(lo+hi)*0.5
            return abs(mid-v)<=10 ? mid : v
        }
        let w=min(b.width,max(1,r.width)), h=min(b.height,max(1,r.height))
        return CGRect(x:pin(r.minX,b.minX,b.maxX-w),y:pin(r.minY,b.minY,b.maxY-h),width:w,height:h)
    }
    func frame(_ size:CGSize,in b:CGRect)->CGRect {
        Self.place(CGRect(x:b.minX+x*(b.width-size.width),y:b.minY+y*(b.height-size.height),
                          width:size.width,height:size.height),in:b)
    }
    static let key="IslandFlow.float.v1"
    static var saved:FloatingAnchor? {
        get {
            guard let data=UserDefaults.standard.data(forKey:key) else{return nil}
            return try? JSONDecoder().decode(Self.self,from:data)
        }
        set {
            if let value=newValue,let data=try? JSONEncoder().encode(value) {UserDefaults.standard.set(data,forKey:key)}
            else {UserDefaults.standard.removeObject(forKey:key)}
        }
    }
}
extension NSScreen {
    var anchorID:String {
        if let n=deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? NSNumber,
           let uuid=CGDisplayCreateUUIDFromDisplayID(n.uint32Value)?.takeRetainedValue() {
            return CFUUIDCreateString(nil,uuid) as String
        }
        return localizedName
    }
}

// Closed-form spring. Retargeting keeps the current velocity. There is no
// minimum step count and no run loop source while stationary.
struct WindowSpring {
    var value:CGFloat
    var speed:CGFloat=0
    mutating func step(to goal:CGFloat,dt:CGFloat) {
        let d=value-goal, a:CGFloat=23, b:CGFloat=14
        let e=exp(-a*dt), c=cos(b*dt), s=sin(b*dt)
        let v=speed
        value=goal+e*(d*c+(v+a*d)/b*s)
        speed=e*(v*c-(a*v+(a*a+b*b)*d)/b*s)
        if abs(value-goal)<0.20 && abs(speed)<9 {value=goal;speed=0}
    }
}
// Separate stationary compact window and one glass sheet. Use AppKit's
// animator for surface appearance, and Core Animation for a brief, small
// content spring. There is no production display link or live window resize.
final class WindowMotion:NSObject {
    private weak var panel:NSPanel?
    private var target=CGRect.zero
    private var show=true,active=false
    private var generation=UUID()
    private let metrics=MotionMetrics()
    var closing:Bool {active && !show}
    var resizing:Bool {false}
    func stop(){generation=UUID();active=false;metrics.finish()}
    func go(_ p:NSPanel,to frame:CGRect,on screen:NSScreen,visible:Bool,animated:Bool,allowedBounds:CGRect?=nil) {
        let goal=FloatingAnchor.place(frame,in:allowedBounds ?? screen.visibleFrame)
        if panel === p && show==visible && target==goal {
            if active || (visible && p.isVisible && p.frame==goal && p.alphaValue==1) || (!visible && !p.isVisible){return}
        }
        let wasVisible=p.isVisible,previousShow=show
        let actualMotion=animated && (!NSWorkspace.shared.accessibilityDisplayShouldReduceMotion || metrics.enabled)
        if panel === p && show && visible && wasVisible && !closing {
            target=goal
            if p.frame != goal {p.setFrame(goal,display:true)}
            return // track changes, feed height and new content cannot restart reveal
        }
        generation=UUID();let id=generation
        panel=p;show=visible;target=goal
        if !actualMotion {
            active=false;metrics.finish()
            if !visible{p.orderOut(nil)}
            if visible && p.frame != goal{p.setFrame(goal,display:true)}
            p.alphaValue=1
            if visible && !p.isVisible {p.orderFrontRegardless()}
            return
        }
        if !visible && !wasVisible {active=false;metrics.finish();return}
        if visible {
            if p.frame != goal{p.setFrame(goal,display:true)}
            if !wasVisible {p.alphaValue=0;p.orderFrontRegardless()}
        }
        // Keep the native glass host in its final frame. Animate its content
        // once, using a small critically-damped spring anchored visually near
        // the top, then let the optical material settle at its original scale.
        if visible && (!wasVisible || !previousShow) {
            let view=p.contentView
            #if compiler(>=6.2)
            let content:NSView?
            if #available(macOS 26,*),let glass=view as? NSGlassEffectView {content=glass.contentView}
            else {content=view}
            #else
            let content=view
            #endif
            if let content {
                content.wantsLayer=true
                if let layer=content.layer {
                    let spring=CASpringAnimation(keyPath:"transform")
                    let current=layer.presentation()?.transform
                    let reduced=CATransform3DConcat(CATransform3DMakeScale(0.96,0.96,1),CATransform3DMakeTranslation(0,4,0))
                    spring.fromValue=NSValue(caTransform3D:wasVisible ? (current ?? CATransform3DIdentity):reduced)
                    spring.toValue=NSValue(caTransform3D:CATransform3DIdentity)
                    spring.mass=1;spring.stiffness=610;spring.damping=46
                    spring.duration=0.28
                    layer.add(spring,forKey:"IslandFlow.sheetAppearance")
                }
            }
        }
        active=true;metrics.begin(on:screen,opening:visible)
        NSAnimationContext.runAnimationGroup{ context in
            context.duration=visible ? 0.21:0.14
            context.timingFunction=CAMediaTimingFunction(name:visible ? .easeOut:.easeIn)
            p.animator().alphaValue=visible ? 1:0
        } completionHandler:{ [weak self,weak p] in
            guard let self,let p,self.generation==id else{return}
            self.active=false;self.metrics.finish()
            if !self.show{p.orderOut(nil);p.alphaValue=1}
        }
    }
}
// Test-only main-runloop display-link cadence; this measures callback delays,
// not actual compositor presentation and never runs on a personal installation.
private final class MotionMetrics:NSObject {
    let enabled=CommandLine.arguments.contains("--motion-metrics-ci")
        && ProcessInfo.processInfo.environment["GITHUB_ACTIONS"]=="true"
        && ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted"
    private var link:CADisplayLink?,last:CFTimeInterval=0,expected:CFTimeInterval=0
    private var samples=[Double]()
    private var missed=0,opening=false
    func begin(on screen:NSScreen,opening:Bool){
        guard enabled else{return}
        finish();self.opening=opening;last=0;samples=[];missed=0
        if #available(macOS 14,*) {
            let next=screen.displayLink(target:self,selector:#selector(tick(_:)))
            next.preferredFrameRateRange=CAFrameRateRange(minimum:60,maximum:60,preferred:60)
            link=next;next.add(to:.main,forMode:.common)
        }
    }
    @objc private func tick(_ sender:CADisplayLink){
        let now=sender.timestamp;expected=max(1.0/120,min(1.0/30,sender.targetTimestamp-now))
        if last>0 {
            let delta=now-last;samples.append(delta*1000)
            missed+=max(0,Int((delta/expected).rounded())-1)
        }
        last=now
    }
    func finish(){
        guard let link else{return}
        link.invalidate();self.link=nil
        if !samples.isEmpty {
            let sorted=samples.sorted()
            print("MOTION_CADENCE",opening ? "open":"close","callbacks",samples.count,"estimatedMissed",missed,"p95ms",String(format:"%.2f",sorted[min(sorted.count-1,Int(Double(sorted.count)*0.95))]),"maxms",String(format:"%.2f",sorted.last ?? 0))
            fflush(stdout)
        }
    }
}
