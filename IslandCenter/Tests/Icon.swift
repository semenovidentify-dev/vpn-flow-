import Foundation
import CoreGraphics
import ImageIO

let root=URL(fileURLWithPath:CommandLine.arguments[1])
for pt in [16,32,128,256,512] {
    for s in [1,2] {
        let n=pt*s
        let colors=CGColorSpace(name:CGColorSpace.sRGB)!
        let ctx=CGContext(data:nil,width:n,height:n,bitsPerComponent:8,bytesPerRow:0,space:colors,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
        ctx.scaleBy(x:CGFloat(n)/1024,y:CGFloat(n)/1024)
        func rect(_ x:CGFloat,_ y:CGFloat,_ w:CGFloat,_ h:CGFloat,_ r:CGFloat) -> CGPath {
            CGPath(roundedRect:.init(x:x,y:y,width:w,height:h),cornerWidth:r,cornerHeight:r,transform:nil)
        }
        let base=rect(88,88,848,848,201)
        ctx.addPath(base);ctx.clip()
        let ramp=CGGradient(colorsSpace:colors,colors:[CGColor(red:0.14,green:0.24,blue:0.69,alpha:1),CGColor(red:0.23,green:0.60,blue:0.95,alpha:1),CGColor(red:0.66,green:0.98,blue:0.93,alpha:1)] as CFArray, locations:[0,0.6,1])!
        ctx.drawLinearGradient(ramp,start:.init(x:150,y:205),end:.init(x:788,y:902),options:[.drawsBeforeStartLocation,.drawsAfterEndLocation])
        ctx.setShadow(offset:.init(width:0,height:-20),blur:44,color:CGColor(gray:0.05,alpha:0.3))
        ctx.addPath(rect(184,416,656,250,125));ctx.setFillColor(CGColor(red:0.03,green:0.06,blue:0.12,alpha:0.93));ctx.fillPath()
        ctx.setShadow(offset:.zero,blur:0,color:nil)
        ctx.setFillColor(CGColor(gray:1,alpha:0.94))
        for (i,h) in [46,95,137,80,40].enumerated() {
            ctx.addPath(rect(412+CGFloat(i)*44,541-CGFloat(h)*0.5,24,CGFloat(h),12));ctx.fillPath()
        }
        ctx.addPath(rect(362,320,300,52,26));ctx.setFillColor(CGColor(gray:1,alpha:0.9));ctx.fillPath()
        let output=root.appendingPathComponent("icon_\(pt)x\(pt)"+(s==2 ? "@2x" : "")+".png")
        let writer=CGImageDestinationCreateWithURL(output as CFURL,"public.png" as CFString,1,nil)!
        CGImageDestinationAddImage(writer,ctx.makeImage()!,nil)
        precondition(CGImageDestinationFinalize(writer))
    }
}
func chunk(_ code:String,_ data:Data) -> Data {
    var length = UInt32(data.count+8).bigEndian
    return Data(code.utf8) + Data(bytes:&length,count:4) + data
}
let names = ["icp4","ic11","icp5","ic12","ic07","ic13","ic08","ic14","ic09","ic10"]
var body = Data()
var index = 0
for pt in [16,32,128,256,512] {
    for s in [1,2] {
        let path = root.appendingPathComponent("icon_\(pt)x\(pt)"+(s==2 ? "@2x" : "")+".png")
        let bytes = try Data(contentsOf:path)
        body += chunk(names[index],bytes)
        index += 1
    }
}
try chunk("icns",body).write(to:URL(fileURLWithPath:CommandLine.arguments[2]))
