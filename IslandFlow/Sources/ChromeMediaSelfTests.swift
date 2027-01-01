import Foundation
import Darwin
enum ChromeMediaSelfTests {
 static func run(){
    let valid=Data("{\"type\":\"state\",\"title\":\"Synthetic\",\"artist\":\"Test\",\"playing\":true,\"position\":1,\"duration\":20,\"canToggle\":true}".utf8)
    precondition(ChromeSnapshot.parse(valid)?.title=="Synthetic")
    precondition(ChromeSnapshot.parse(Data("{\"type\":\"evil\"}".utf8))==nil)
    precondition(ChromeFrame.encode(Data(count:4097))==nil)
    var fds:[Int32]=[0,0];precondition(pipe(&fds)==0)
    precondition(ChromeFrame.write(fds[1],valid));precondition(ChromeFrame.read(fds[0])==valid)
    close(fds[0]);close(fds[1]);print("Chrome native message framing, bounds and schema PASS")
 }
}