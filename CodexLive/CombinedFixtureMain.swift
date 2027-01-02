import Foundation
@main struct CombinedFixture {
    static func main() throws {
        ChromeSnapshot.selfTest()
        let old = Data("{\"windows\":[{\"remaining\":70,\"minutes\":300}],\"sampledAt\":0,\"fixture\":false}".utf8)
        let previous = try JSONDecoder().decode(QuotaData.ContentState.self, from: old)
        precondition(previous.media == nil && previous.windows[0].remaining == 70)
        let m = QuotaData.Media(title:String(repeating:"🎼",count:160),artist:String(repeating:"🎸",count:120),artwork:Data(repeating:1,count:1900),playing:true,position:30,duration:200,sampledAt:Date(),canToggle:true,canPrevious:true,canNext:true,pending:false,session:"test")
        let s = QuotaData.ContentState(windows:[.init(remaining:70,minutes:300,reset:nil),.init(remaining:40,minutes:10080,reset:nil)],sampledAt:Date(),fixture:false,media:m,quotaAvailable:true)
        let bounded = s.bounded()
        precondition(bounded.media?.artwork == nil && bounded.windows == s.windows)
        let encoded = try JSONEncoder().encode(bounded)
        precondition(encoded.count < 4096)
        let roundTrip = try JSONDecoder().decode(QuotaData.ContentState.self,from:encoded)
        precondition(roundTrip == bounded)
        print("PASS backward-compatible quota state, Unicode and large thumbnail bounded below 4KB, media and quota preserved")
    }
}
