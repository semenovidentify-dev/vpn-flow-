// Disposable hosted test window only. A visual reference behind the island
// demonstrates real blur/refraction and contrast on known bright/dark colors.
// It never changes wallpaper or reads the screen on a personal installation.
import AppKit
final class BackdropView:NSView {
    let bright:Bool
    init(bright:Bool){self.bright=bright;super.init(frame:.zero)}
    required init?(coder:NSCoder){fatalError()}
    override func draw(_ dirtyRect:NSRect){
        let palettes:[[NSColor]]=[
            [NSColor(srgbRed:0.91,green:0.86,blue:0.76,alpha:1),NSColor(srgbRed:0.75,green:0.86,blue:0.94,alpha:1),NSColor(srgbRed:0.93,green:0.79,blue:0.83,alpha:1)],
            [NSColor(srgbRed:0.09,green:0.12,blue:0.19,alpha:1),NSColor(srgbRed:0.20,green:0.12,blue:0.27,alpha:1),NSColor(srgbRed:0.12,green:0.22,blue:0.24,alpha:1)]
        ]
        let p=palettes[bright ? 0:1]
        for (i,c) in p.enumerated(){
            c.setFill();NSBezierPath(rect:NSRect(x:CGFloat(i)*bounds.width/3,y:0,width:bounds.width/3+1,height:bounds.height)).fill()
        }
        let line=bright ? NSColor(srgbRed:0.1,green:0.21,blue:0.34,alpha:0.27):NSColor(srgbRed:0.70,green:0.81,blue:0.94,alpha:0.35)
        line.setStroke()
        for i in stride(from:0.0,through:Double(bounds.width),by:32.0) {
            let path=NSBezierPath();path.move(to:CGPoint(x:i,y:0));path.line(to:CGPoint(x:i+50,y:bounds.height));path.lineWidth=1.5;path.stroke()
        }
        let words="SYNTHETIC BACKDROP   •   LIGHT & COLOR"
        words.draw(at:CGPoint(x:18,y:max(10,bounds.height-45)),withAttributes:[.font:NSFont.systemFont(ofSize:13,weight:.medium),.foregroundColor:bright ? NSColor.darkGray:NSColor.lightGray])
    }
}
@main struct HostedBackdrop{
    static func main(){
        let env=ProcessInfo.processInfo.environment
        guard env["GITHUB_ACTIONS"]=="true",env["RUNNER_ENVIRONMENT"]=="github-hosted",let screen=NSScreen.main else{return}
        let bright=CommandLine.arguments.contains("bright")
        let app=NSApplication.shared;app.setActivationPolicy(.accessory)
        let w:CGFloat=600,h:CGFloat=320,top=screen.visibleFrame.maxY
        let box=CGRect(x:screen.frame.midX-w/2,y:top-h,width:w,height:h)
        let window=NSWindow(contentRect:box,styleMask:[.borderless],backing:.buffered,defer:false)
        window.level = .normal;window.isOpaque=true;window.hasShadow=false;window.isReleasedWhenClosed=false
        window.contentView=BackdropView(bright:bright)
        window.orderFrontRegardless()
        print("BACKDROP_READY \(bright ? "bright":"dark")");fflush(stdout)
        app.run()
        _=window
    }
}
