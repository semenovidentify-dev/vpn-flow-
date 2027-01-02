import AppKit
import CoreGraphics

// Hosted synthetic input only. The production app never generates events.
let x = Double(CommandLine.arguments[1])!, y = Double(CommandLine.arguments[2])!
let pt = CGPoint(x:x,y:y)
let source = CGEventSource(stateID:.hidSystemState)
CGEvent(mouseEventSource:source,mouseType:.mouseMoved,mouseCursorPosition:pt,mouseButton:.left)?.post(tap:.cghidEventTap)
Thread.sleep(forTimeInterval:0.12)
CGEvent(mouseEventSource:source,mouseType:.leftMouseDown,mouseCursorPosition:pt,mouseButton:.left)?.post(tap:.cghidEventTap)
Thread.sleep(forTimeInterval:0.25)
print("CLICK_PROBE combined=\(CGEventSource.buttonState(.combinedSessionState,button:.left))")
CGEvent(mouseEventSource:source,mouseType:.leftMouseUp,mouseCursorPosition:pt,mouseButton:.left)?.post(tap:.cghidEventTap)
Thread.sleep(forTimeInterval:0.12)
