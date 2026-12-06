import AppKit
import ApplicationServices
import CoreGraphics
import AVFoundation
import Speech

// Read-only platform probe; no permission prompts, data capture or external network.
// A headless runner's denied state is expected and is not a failure.
let accessibility = AXIsProcessTrusted()
let screen = CGPreflightScreenCaptureAccess()
let microphone = AVCaptureDevice.authorizationStatus(for: .audio)
let russian = SFSpeechRecognizer(locale: Locale(identifier: "ru-RU"))
let system = AXUIElementCreateSystemWide()
var focused: CFTypeRef?
let result = AXUIElementCopyAttributeValue(system, kAXFocusedApplicationAttribute as CFString, &focused)
print("AX trust: \(accessibility)")
print("Screen permission: \(screen)")
print("Microphone authorization: \(microphone.rawValue)")
print("Russian on-device speech supported: \(russian?.supportsOnDeviceRecognition ?? false)")
print("AXFocusedApplication code: \(result.rawValue)")
print("Frontmost app available: \(NSWorkspace.shared.frontmostApplication != nil)")
