import AppKit
import CoreGraphics
import Foundation
let display=CGMainDisplayID()
let args=CommandLine.arguments
let opts=[kCGDisplayShowDuplicateLowResolutionModes as String:true] as CFDictionary
let modes=CGDisplayCopyAllDisplayModes(display,opts) as? [CGDisplayMode] ?? []
if args.count>1 && args[1]=="get" {
    if let m=CGDisplayCopyDisplayMode(display){print(m.ioDisplayModeID)}
}
else if args.count>2 && args[1]=="set",let id=Int32(args[2]),let m=modes.first(where:{$0.ioDisplayModeID==id}){
    let result=CGDisplaySetDisplayMode(display,m,nil);print(result.rawValue);exit(result == .success ? 0:2)
}
else if args.count>1 && args[1]=="1920" {
    if let m=modes.first(where:{$0.width==1920 && $0.height==1080}) {
        let result=CGDisplaySetDisplayMode(display,m,nil);print("requested \(m.width)x\(m.height) actualPixels=\(m.pixelWidth)x\(m.pixelHeight) code=\(result.rawValue)")
        if result == .success {fflush(stdout);Thread.sleep(forTimeInterval:2);print("holding mode pixels=\(CGDisplayPixelsWide(display))x\(CGDisplayPixelsHigh(display)) NSScreen=\(NSScreen.main?.frame.debugDescription ?? "none")");fflush(stdout);Thread.sleep(forTimeInterval:320)}
        exit(result == .success ? 0:2)
    };exit(3)
}
else {
 for m in modes{print("id=\(m.ioDisplayModeID) logical=\(m.width)x\(m.height) pixels=\(m.pixelWidth)x\(m.pixelHeight)")}
 print("NSScreen: \(NSScreen.main?.frame.debugDescription ?? "none")")
}