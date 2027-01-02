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
final class WindowMotion:NSObject {
    private weak var panel:NSPanel?
    private var link:CADisplayLink?
    private var time:CFTimeInterval=0
    private var target=CGRect.zero, bounds=CGRect.zero
    private var position=[WindowSpring]()
    private var alpha:CGFloat=1
    private var show=true
    var closing:Bool {link != nil && !show}
    var resizing:Bool {link != nil && show && panel?.frame.size != target.size}
    func stop(){link?.invalidate();link=nil;position.removeAll()}
    private func fields(_ f:CGRect)->[CGFloat]{[f.midX,f.maxY,f.width,f.height]}
    func go(_ p:NSPanel,to frame:CGRect,on screen:NSScreen,visible:Bool,animated:Bool,allowedBounds:CGRect?=nil) {
        panel=p;show=visible;bounds=allowedBounds ?? screen.visibleFrame
        target=FloatingAnchor.place(frame,in:bounds)
        if !animated || NSWorkspace.shared.accessibilityDisplayShouldReduceMotion {
            finish();return
        }
        if !p.isVisible {
            guard visible else{stop();return}
            p.setFrame(target,display:true)
            p.alphaValue=0;p.orderFrontRegardless()
        }
        if link != nil {return}
        if p.frame==target && p.alphaValue==1 && show {return}
        alpha=p.alphaValue
        position=fields(p.frame).map{WindowSpring(value:$0)}
        let next=screen.displayLink(target:self,selector:#selector(tick(_:)))
        next.preferredFrameRateRange=CAFrameRateRange(minimum:30,maximum:60,preferred:60)
        time=CACurrentMediaTime();link=next
        next.add(to:.main,forMode:.common)
    }
    @objc private func tick(_ sender:CADisplayLink){
        guard let p=panel else{stop();return}
        if NSWorkspace.shared.accessibilityDisplayShouldReduceMotion{finish();return}
        let now=CACurrentMediaTime(), dt=CGFloat(max(0,now-time));time=now
        let goals=fields(target)
        for i in position.indices {position[i].step(to:goals[i],dt:dt)}
        let v=position.map{$0.value}
        let w=v[2].rounded(), h=v[3].rounded()
        let r=FloatingAnchor.place(CGRect(x:(v[0]-w/2).rounded(),y:(v[1]-h).rounded(),width:w,height:h),in:bounds)
        if p.frame != r {p.setFrame(r,display:true)}
        alpha=min(1,max(0,alpha+(show ? 7.5 : -8.5)*dt))
        let opacity=alpha*alpha*(3-2*alpha)
        if opacity != p.alphaValue {p.alphaValue=opacity}
        if (!show && alpha==0) || (show && alpha==1 && v==goals) {finish()}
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
