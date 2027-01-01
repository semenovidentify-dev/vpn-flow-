import Foundation
final class MockNativeAccess: NativeMediaAccess {
    var isRunning=false
    var reads:[(MediaSource,Bool,MusicAction?)]=[]
    var result:NativeRead = .consentRequired
    func running(_ source:MediaSource)->Bool{isRunning}
    func read(_ source:MediaSource,ask:Bool,action:MusicAction?,completion:@escaping(NativeRead)->Void){
        reads.append((source,ask,action));let copy=result;completion(copy)
    }
}
enum NativeMediaSelfTests {
    static func run(){
        let a=MockNativeAccess();let r=NativeMediaRemote(access:a,observe:false)
        r.setVisible(true);precondition(a.reads.isEmpty)
        a.isRunning=true;r.select(.appleMusic)
        precondition(a.reads.count==1 && a.reads[0].1==false && !r.canControl)
        r.setExpanded(true);precondition(a.reads.count==1)
        let state=MusicState(track:MusicTrack(title:"Synthetic",artist:"Test"),playing:true,progress:15,duration:20,volume:nil)
        a.result = .state(MusicStatus(online:true,state:state,result:nil))
        r.authorize();precondition(a.reads.last?.1==true && r.canControl)
        r.send(.next);precondition(a.reads.last?.2 == .next && r.status?.state?.track?.title == "Synthetic")
        r.setSuspended(true);let n=a.reads.count;r.send(.toggle);r.setExpanded(false);precondition(n==a.reads.count)
        r.setSuspended(false);precondition(a.reads.count==n+1)
        r.setVisible(false);let m=a.reads.count;r.send(.previous);precondition(m==a.reads.count)
        precondition(AppleEventMediaAccess.script(.appleMusic,action:.toggle)!.contains("playpause"))
        precondition(AppleEventMediaAccess.script(.spotify,action:.next)!.contains(" / 1000.0"))
        precondition(AppleEventMediaAccess.script(.musicFlow,action:nil)==nil)
        print("Native media: no closed-player reads, explicit consent, command, sleep/visibility and static allowlist PASS")
    }
}
