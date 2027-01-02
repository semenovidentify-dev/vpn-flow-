import AppKit
import ImageIO

enum CoverArt {
    // The browser supplies a tiny origin-clean JPEG. Music can supply local data.
    // Avoid NSImage(url:) and external references, and bound the decoded thumbnail.
    static func image(_ data:Data) -> NSImage? {
        guard data.count <= 4_194_304, data.starts(with:[0xff,0xd8,0xff]) || data.starts(with:[137,80,78,71,13,10,26,10]),
              let source = CGImageSourceCreateWithData(data as CFData,nil),
              CGImageSourceGetCount(source)==1,
              let info = CGImageSourceCopyPropertiesAtIndex(source,0,nil) as? [CFString:Any],
              let w=info[kCGImagePropertyPixelWidth] as? Int,
              let h=info[kCGImagePropertyPixelHeight] as? Int,
              (1...4096).contains(w), (1...4096).contains(h) else {return nil}
        let options:[CFString:Any]=[kCGImageSourceCreateThumbnailFromImageAlways:true,
            kCGImageSourceThumbnailMaxPixelSize:224, kCGImageSourceCreateThumbnailWithTransform:true]
        guard let cg=CGImageSourceCreateThumbnailAtIndex(source,0,options as CFDictionary) else {return nil}
        return NSImage(cgImage:cg,size:NSSize(width:cg.width,height:cg.height))
    }
}
