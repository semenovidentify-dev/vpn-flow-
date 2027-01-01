// Two silent files for Music.app in an empty ephemeral library. No service required.
import Foundation
import AVFoundation
import CoreMedia
guard ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted" else{exit(2)}
let args=CommandLine.arguments
let audio=AVURLAsset(url:URL(fileURLWithPath:args[1]))
let cover=try Data(contentsOf:URL(fileURLWithPath:args[2]))
func item(_ key:AVMetadataIdentifier,_ value:NSObject & NSCopying,_ type:String)->AVMetadataItem{
    let m=AVMutableMetadataItem();m.identifier=key;m.value=value;m.dataType=type;return m
}
for n in 1...2 {
    let v=AVAssetExportSession(asset:audio,presetName:AVAssetExportPresetAppleM4A)!
    v.outputFileType = .m4a
    v.outputURL=URL(fileURLWithPath:args[3]+"/Island-\(n).m4a")
    v.metadata=[
        item(.iTunesMetadataSongName,"Island Flow · 0\(n)" as NSString,kCMMetadataBaseDataType_UTF8 as String),
        item(.iTunesMetadataArtist,"Локальная запись" as NSString,kCMMetadataBaseDataType_UTF8 as String),
        item(.iTunesMetadataAlbum,"Проверка управления" as NSString,kCMMetadataBaseDataType_UTF8 as String),
        item(.iTunesMetadataCoverArt,cover as NSData,kCMMetadataBaseDataType_JPEG as String)]
    let wait=DispatchSemaphore(value:0)
    v.exportAsynchronously{wait.signal()}
    guard wait.wait(timeout:.now()+20) == .success,v.status == .completed else{print(v.error as Any);exit(3)}
    print("Local M4A \(n) ready")
}
