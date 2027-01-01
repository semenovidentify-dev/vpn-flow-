import AppKit
import Foundation

// Original vector mark drawn on the build Mac, no font or third-party assets.
let folder=URL(fileURLWithPath:CommandLine.arguments[1])
for pt in [16,32,128,256,512] {
    for scale in [1,2] {
        let n=pt*scale
        let image=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:n,pixelsHigh:n,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
        let context=NSGraphicsContext(bitmapImageRep:image)!
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current=context
        context.cgContext.scaleBy(x:CGFloat(n)/1024,y:CGFloat(n)/1024)
        let base=NSBezierPath(roundedRect:NSRect(x:92,y:92,width:840,height:840),xRadius:192,yRadius:192)
        NSGradient(starting:NSColor(srgbRed:0.16,green:0.32,blue:0.55,alpha:1),ending:NSColor(srgbRed:0.52,green:0.82,blue:1,alpha:1))!.draw(in:base,angle:72)
        let capsule=NSBezierPath(roundedRect:NSRect(x:174,y:343,width:676,height:338),xRadius:169,yRadius:169)
        NSColor(srgbRed:0.034,green:0.046,blue:0.07,alpha:1).setFill();capsule.fill()
        NSColor.white.setFill()
        for (i,h) in [76,150,224,132,72].enumerated() {
            NSBezierPath(roundedRect:NSRect(x:329+i*80,y:512-h/2,width:46,height:h),xRadius:23,yRadius:23).fill()
        }
        NSGraphicsContext.restoreGraphicsState()
        let suffix=scale==1 ? "" : "@2x"
        try! image.representation(using:.png,properties:[:])!.write(to:folder.appendingPathComponent("icon_\(pt)x\(pt)\(suffix).png"))
    }
}
