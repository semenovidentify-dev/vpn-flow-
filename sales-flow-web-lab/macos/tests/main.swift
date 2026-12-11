import Foundation
func require(_ value: @autoclosure () -> Bool, _ label: String) {
    if !value() { fatalError(label) }
}
let marker="SFTEST-"+String(repeating:"a",count:24)
require(ProbeCore.validMarker(marker),"valid marker")
for invalid in ["",marker+"\n",marker+"x","SFTEST-"+String(repeating:"A",count:24),"' ; alert(1)"] {
    require(!ProbeCore.validMarker(invalid),"invalid marker")
    require(ProbeCore.script(invalid)==nil,"invalid script")
}
require(ProbeCore.official(URL(string:"https://web.telegram.org/k/#test")),"official")
for invalid in ["https://web.telegram.org.evil/k/","https://user@web.telegram.org/k/","http://web.telegram.org/k/","https://web.telegram.org/k/?x=1","https://web.telegram.org:443/k/","https://web.telegram.org/a/"] {
    require(!ProbeCore.official(URL(string:invalid)),"reject origin")
}
require(Set((0..<100).map{_ in ProbeCore.newMarker()}).count==100,"unique markers")
require((0..<100).allSatisfy{_ in ProbeCore.validMarker(ProbeCore.newMarker())},"valid generated markers")
let report=ProbeCore.report(observed:true,elapsed:1.5)
require(report["observed"] as? Bool == true,"observed")
require(report["live_transport_verified"] as? Bool == false,"no false claims")
require(report["elapsed_from_arm_seconds"] as? Double == 1.5,"elapsed")
require(ProbeCore.report(observed:false,elapsed:-1)["elapsed_from_arm_seconds"] as? Double == 0,"negative")
let script=ProbeCore.script(marker)!
require(script.contains("const marker = '"+marker+"'"),"Swift interpolation")
if CommandLine.arguments.count==2 {
    try script.write(toFile:CommandLine.arguments[1],atomically:true,encoding:.utf8)
}
print("PASS: actual Swift Foundation core, origin, marker, report and interpolation")
