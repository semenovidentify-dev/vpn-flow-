import AppKit
let size = 1024
let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: size, pixelsHigh: size, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
NSColor.clear.setFill()
NSRect(x:0,y:0,width:1024,height:1024).fill()
NSColor(srgbRed:1, green:86.0/255, blue:63.0/255, alpha:1).setFill()
NSBezierPath(roundedRect:NSRect(x:70,y:70,width:884,height:884),xRadius:210,yRadius:210).fill()
NSColor.white.setStroke()
for radius in [CGFloat(250),CGFloat(145)] {
 let p = NSBezierPath(ovalIn:NSRect(x:512-radius,y:512-radius,width:radius*2,height:radius*2))
 p.lineWidth=34; p.stroke()
}
NSColor.white.setFill()
NSBezierPath(ovalIn:NSRect(x:485,y:485,width:54,height:54)).fill()
let line=NSBezierPath()
line.move(to:NSPoint(x:512,y:512));line.line(to:NSPoint(x:695,y:695))
line.lineWidth=38;line.lineCapStyle = .round;line.stroke()
NSGraphicsContext.restoreGraphicsState()
try bitmap.representation(using:NSBitmapImageRep.FileType.png,properties:[:])!.write(to:URL(fileURLWithPath:CommandLine.arguments[1]))
