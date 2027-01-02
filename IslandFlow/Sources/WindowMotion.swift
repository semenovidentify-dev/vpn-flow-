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
// The menu strip and detached sheet are two fixed geometry states. Switching
// between them is an opacity transition, not a spring that drags the glass
// across the gap. Same-state height updates use monotonic ease-out.
final class WindowMotion:NSObject {
    private weak var panel:NSPanel?
    private var link:CADisplayLink?
    private var started:CFTimeInterval=0
    private var target=CGRect.zero,bounds=CGRect.zero,origin=CGRect.zero
    private var initialAlpha:CGFloat=1
    private var duration:CFTimeInterval=0.16
    private var show=true
    var closing:Bool {link != nil && !show}
    var resizing:Bool {link != nil && show && panel?.frame.size != target.size}
    func stop(){link?.invalidate();link=nil}
    func go(_ p:NSPanel,to frame:CGRect,on screen:NSScreen,visible:Bool,animated:Bool,allowedBounds:CGRect?=nil) {
        let newBounds=allowedBounds ?? screen.visibleFrame
        let goal=FloatingAnchor.place(frame,in:newBounds)
        if panel === p && show==visible && target==goal && bounds==newBounds {
            if link != nil || (visible && p.isVisible && p.frame==goal && p.alphaValue==1) || (!visible && !p.isVisible){return}
        }
        stop();panel=p;show=visible;bounds=newBounds;target=goal
        if !animated || NSWorkspace.shared.accessibilityDisplayShouldReduceMotion {finish();return}
        if !p.isVisible && !visible {return}
        let changesPresentation=(p.frame.height<=36) != (goal.height<=36)
        if visible && (!p.isVisible || changesPresentation) {
            // Fixed destination first; never animate an intermediate window
            // over menu icons, Chrome tabs or the pointer.
            p.alphaValue=0;p.setFrame(goal,display:true)
            if !p.isVisible {p.orderFrontRegardless()}
        }
        origin=p.frame;initialAlpha=p.alphaValue
        if (visible && origin==goal && initialAlpha==1){return}
        duration=visible ? 0.18:0.14
        let next=screen.displayLink(target:self,selector:#selector(tick(_:)))
        next.preferredFrameRateRange=CAFrameRateRange(minimum:30,maximum:60,preferred:60)
        started=CACurrentMediaTime();link=next
        next.add(to:.main,forMode:.common)
    }
    @objc private func tick(_ sender:CADisplayLink){
        guard let p=panel else{stop();return}
        if NSWorkspace.shared.accessibilityDisplayShouldReduceMotion{finish();return}
        let t=CGFloat(min(1,max(0,(CACurrentMediaTime()-started)/duration)))
        let eased=1-pow(1-t,3)
        if show && origin != target {
            func mix(_ a:CGFloat,_ b:CGFloat)->CGFloat{a+(b-a)*eased}
            let w=mix(origin.width,target.width).rounded(),h=mix(origin.height,target.height).rounded()
            let r=FloatingAnchor.place(CGRect(x:(mix(origin.midX,target.midX)-w/2).rounded(),y:(mix(origin.maxY,target.maxY)-h).rounded(),width:w,height:h),in:bounds)
            if p.frame != r {p.setFrame(r,display:true)}
        }
        let opacity=initialAlpha+((show ? 1:0)-initialAlpha)*eased
        if abs(p.alphaValue-opacity)>0.001 {p.alphaValue=opacity}
        if t>=1 {finish()}
    }
    private func finish(){
        stop()
        guard let p=panel else{return}
        if !show {p.orderOut(nil)}
        if show && p.frame != target {p.setFrame(target,display:true)}
        p.alphaValue=1
        if show && !p.isVisible {p.orderFrontRegardless()}
    }
}
