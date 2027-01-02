import AppKit
import AVFoundation
import MediaPlayer

guard ProcessInfo.processInfo.environment["GITHUB_ACTIONS"]=="true",ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted" else{exit(2)}
func appendLE<T:FixedWidthInteger>(_ x:T,_ d:inout Data){var v=x.littleEndian;withUnsafeBytes(of:&v){d.append(contentsOf:$0)}}
func wave()->Data {
    let count=UInt32(8000*120*2)
    var d=Data("RIFF".utf8);appendLE(count+36,&d);d.append(Data("WAVEfmt ".utf8));appendLE(UInt32(16),&d);appendLE(UInt16(1),&d);appendLE(UInt16(1),&d);appendLE(UInt32(8000),&d);appendLE(UInt32(16000),&d);appendLE(UInt16(2),&d);appendLE(UInt16(16),&d);d.append(Data("data".utf8));appendLE(count,&d);d.append(Data(count:Int(count)));return d
}
final class AppDelegate:NSObject,NSApplicationDelegate {
    var player:AVAudioPlayer?
    var window:NSWindow?
    func applicationDidFinishLaunching(_ notification:Notification) {
        window=NSWindow(contentRect:CGRect(x:100,y:100,width:320,height:180),styleMask:[.titled,.closable],backing:.buffered,defer:false)
        window?.title="Synthetic AX media fixture";window?.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        do {
            player=try AVAudioPlayer(data:wave())
            player?.numberOfLoops = -1
            guard player?.play()==true else{exit(3)}
            let center=MPNowPlayingInfoCenter.default()
            center.nowPlayingInfo=[MPMediaItemPropertyTitle:"AX-MEDIA-FIXTURE-ALPHA",MPMediaItemPropertyArtist:"AX-MEDIA-FIXTURE-ARTIST",MPMediaItemPropertyPlaybackDuration:120.0,MPNowPlayingInfoPropertyElapsedPlaybackTime:30.0,MPNowPlayingInfoPropertyPlaybackRate:1.0]
            center.playbackState = .playing
            MPRemoteCommandCenter.shared().pauseCommand.addTarget{[weak self] _ in self?.player?.pause();center.playbackState = .paused;return .success}
            MPRemoteCommandCenter.shared().playCommand.addTarget{[weak self] _ in if self?.player?.play()==true {center.playbackState = .playing;return .success};return .commandFailed}
            print("PASS own now playing fixture AVAudioPlayer started")
        } catch {exit(4)}
    }
}
let app=NSApplication.shared;let delegate=AppDelegate();app.delegate=delegate;app.setActivationPolicy(.regular);app.run()
