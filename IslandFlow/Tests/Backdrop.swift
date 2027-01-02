// Temporary AppKit photo viewer for hosted CI, never bundled. No desktop preferences changed.
import AppKit
guard ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted",
      CommandLine.arguments.count==2 else{exit(2)}
let app=NSApplication.shared
app.setActivationPolicy(.accessory)
let fm=FileManager.default
let theme=CommandLine.arguments[1]
var photos=[URL]()
for folder in ["/System/Library/Desktop Pictures","/Library/Desktop Pictures","/Library/User Pictures/Nature","/System/Library/User Pictures/Nature","/Library/User Pictures/Landscapes"]{
    let base=URL(fileURLWithPath:folder)
    if let list=fm.enumerator(at:base,includingPropertiesForKeys:[.fileSizeKey],options:[.skipsHiddenFiles]) {
        for case let file as URL in list {
            if !["heic","jpg","jpeg","png","tiff"].contains(file.pathExtension.lowercased()){continue}
            guard let s=try? file.resourceValues(forKeys:[.fileSizeKey]).fileSize, s>4000 else{continue}
            photos.append(file)
        }
    }
}
let window=NSWindow(contentRect:NSScreen.main!.visibleFrame,styleMask:.borderless,backing:.buffered,defer:false)
window.hasShadow=false
window.ignoresMouseEvents=true
window.appearance=NSAppearance(named:theme=="light" ? .aqua : .darkAqua)
window.backgroundColor=theme=="light" ? .white : NSColor(white:0.065,alpha:1)
let picture=NSImageView(frame:window.contentView!.bounds)
picture.imageScaling = .scaleProportionallyUpOrDown
picture.autoresizingMask=[.width,.height]
let ordered=photos.sorted{$0.path<$1.path}.filter{!$0.path.contains("Solid Colors")}
func brightness(_ img:NSImage)->Double {
    let sample=NSImage(size:NSSize(width:8,height:8))
    sample.lockFocus()
    img.draw(in:CGRect(x:0,y:0,width:8,height:8),from:.zero,operation:.copy,fraction:1)
    sample.unlockFocus()
    guard let tiff=sample.tiffRepresentation,let bitmap=NSBitmapImageRep(data:tiff) else{return 0.5}
    var lightness=0.0
    for i in 2...5 {for j in 0...1 {
        if let c=bitmap.colorAt(x:i,y:j)?.usingColorSpace(.sRGB){lightness+=0.2126*c.redComponent+0.7152*c.greenComponent+0.0722*c.blueComponent}
    }}
    return lightness/8
}
var best=theme=="light" ? -1.0 : 2.0
var fileUsed=""
for file in ordered.prefix(55) {
    autoreleasepool{
        guard let img=NSImage(contentsOf:file),img.size.width>200,img.size.height>160 else{return}
        let b=brightness(img)
        if (theme=="light" && b>best) || (theme=="dark" && b<best) {
            fileUsed=file.lastPathComponent;best=b;picture.image=img
        }
    }
}
print("Appearance \(theme) • available \(ordered.count), \(fileUsed), upper area luma \(best)")
if picture.image != nil {window.contentView=picture}
window.orderFrontRegardless()
print("READY");fflush(stdout)
app.run()
