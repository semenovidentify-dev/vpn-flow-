import AppKit
import CoreGraphics

// Hosted synthetic input only. The production app never generates events.
let x = Double(CommandLine.arguments[1])!, y = Double(CommandLine.arguments[2])!
let pt = CGPoint(x:x,y:y)
let source = CGEventSource(stateID:.combinedSessionState)
CGWarpMouseCursorPosition(pt)
CGEvent(mouseEventSource:source,mouseType:.mouseMoved,mouseCursorPosition:pt,mouseButton:.left)?.post(tap:.cgSessionEventTap)
Thread.sleep(forTimeInterval:0.12)
CGEvent(mouseEventSource:source,mouseType:.leftMouseDown,mouseCursorPosition:pt,mouseButton:.left)?.post(tap:.cgSessionEventTap)
Thread.sleep(forTimeInterval:CommandLine.arguments.count > 3 ? Double(CommandLine.arguments[3])! : 0.14)
print("CLICK_PROBE combined=\(CGEventSource.buttonState(.combinedSessionState,button:.left)) hid=\(CGEventSource.buttonState(.hidSystemState,button:.left)) location=\(NSEvent.mouseLocation) CG=\(String(describing:CGEvent(source:nil)?.location))")
CGEvent(mouseEventSource:source,mouseType:.leftMouseUp,mouseCursorPosition:pt,mouseButton:.left)?.post(tap:.cgSessionEventTap)
Thread.sleep(forTimeInterval:0.12)
