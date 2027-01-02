
import Foundation
import MediaPlayer
import AppKit
import ApplicationServices
import Darwin

// Read-only synthetic experiment. No production app links MediaRemote,
// no entitlements, injection, privilege changes or command emission.
// Output only booleans about the unique local CI marker, never media text.
let marker="IslandFlow CI Synthetic Media"
let own=MPNowPlayingInfoCenter.default().nowPlayingInfo
let publicTitle=own?[MPMediaItemPropertyTitle] as? String
print("PUBLIC independent title match=\(publicTitle==marker) artwork=\(publicTitle==marker && own?[MPMediaItemPropertyArtwork] != nil) position=\(publicTitle==marker && own?[MPNowPlayingInfoPropertyElapsedPlaybackTime] != nil)")

// Ordinary process, ordinary dlopen read only. If the OS returns no data,
// conclude unavailable; no attempt to impersonate an entitled process.
typealias NowPlayingReply=@convention(block) (CFDictionary?)->Void
typealias ReadNowPlaying=@convention(c) (DispatchQueue,NowPlayingReply)->Void
if let handle=dlopen("/System/Library/PrivateFrameworks/MediaRemote.framework/MediaRemote",RTLD_LAZY),
   let symbol=dlsym(handle,"MRMediaRemoteGetNowPlayingInfo") {
    let get=unsafeBitCast(symbol,to:ReadNowPlaying.self)
    let group=DispatchGroup();group.enter()
    let queue=DispatchQueue(label:"island.synthetic.media.read")
    let callback:NowPlayingReply={ raw in
        let info=raw as? [String:Any]
        let matched=info?["kMRMediaRemoteNowPlayingInfoTitle"] as? String == marker
        print("DIRECT ordinary process callback=true marker=\(matched) artwork=\(matched && info?["kMRMediaRemoteNowPlayingInfoArtworkData"] != nil) position=\(matched && info?["kMRMediaRemoteNowPlayingInfoElapsedTime"] != nil) duration=\(matched && info?["kMRMediaRemoteNowPlayingInfoDuration"] != nil)")
        group.leave()
    }
    get(queue,callback)
    let complete=group.wait(timeout:.now()+2) == .success
    if !complete {print("DIRECT ordinary process callback=false (timeout); no retry")}
    if complete {dlclose(handle)}
} else {print("DIRECT symbol absent; no retry")}

// Only observe visible system Now Playing control; do not read Notification
// Center, Chrome data, other app trees, or print accessibility content.
func attr(_ e:AXUIElement,_ key:String)->CFTypeRef? {
    var v:CFTypeRef?
    return AXUIElementCopyAttributeValue(e,key as CFString,&v) == .success ? v:nil
}
func string(_ e:AXUIElement,_ key:String)->String {
    attr(e,key) as? String ?? ""
}
func children(_ e:AXUIElement)->[AXUIElement] {
    Array(((attr(e,kAXVisibleChildrenAttribute as String) as? [AXUIElement]) ?? (attr(e,kAXChildrenAttribute as String) as? [AXUIElement]) ?? []).prefix(40))
}
let trusted=AXIsProcessTrusted()
var match=false,metadataSurface=false,count=0
if trusted,let app=NSRunningApplication.runningApplications(withBundleIdentifier:"com.apple.controlcenter").first {
    let element=AXUIElementCreateApplication(app.processIdentifier)
    AXUIElementSetMessagingTimeout(element,0.12)
    var budget=100
    func walk(_ node:AXUIElement,_ depth:Int,_ within:Bool){
        guard budget>0,depth<8 else{return};budget-=1
        let title=string(node,kAXTitleAttribute as String)
        let desc=string(node,kAXDescriptionAttribute as String)
        let id=string(node,kAXIdentifierAttribute as String)
        let scope=within || [title,desc,id].contains(where:{$0.localizedCaseInsensitiveContains("Now Playing") || $0.localizedCaseInsensitiveContains("NowPlaying")})
        if scope {metadataSurface=true;count+=1
            if [title,desc,string(node,kAXValueAttribute as String)].contains(where:{$0.contains(marker)}){match=true}
        }
        // Never navigate or press the system Control Center.
        for child in children(node){walk(child,depth+1,scope)}
    }
    if let windows=attr(element,kAXWindowsAttribute as String) as? [AXUIElement] {
        for window in windows.prefix(5){walk(window,0,false)}
    }
    if let bar=attr(element,kAXExtrasMenuBarAttribute as String),CFGetTypeID(bar)==AXUIElementGetTypeID(){
        walk(bar as! AXUIElement,0,false)
    }
}
print("VISIBLE AX trusted=\(trusted) nowplaying-surface=\(metadataSurface) marker=\(match) scope-elements=\(count)")
