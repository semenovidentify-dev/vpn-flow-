import CoreGraphics
import Foundation
let args=CommandLine.arguments
guard args.count==2,CGPreflightPostEventAccess() else{exit(2)}
let key:CGKeyCode,flags:CGEventFlags
switch args[1]{
case "goto":key=5;flags=[.maskCommand,.maskShift]
case "paste":key=9;flags=[.maskCommand]
case "return":key=36;flags=[]
case "escape":key=53;flags=[]
default:exit(3)
}
for down in [true,false]{guard let event=CGEvent(keyboardEventSource:nil,virtualKey:key,keyDown:down) else{exit(4)};event.flags=flags;event.post(tap:.cghidEventTap);Thread.sleep(forTimeInterval:0.06)}
