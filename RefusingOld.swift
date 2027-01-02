import AppKit
@main final class Refusal: NSObject, NSApplicationDelegate {
  static var keep: Refusal?
  static func main() {
    let a = NSApplication.shared
    let d = Refusal(); keep = d; a.delegate = d; a.setActivationPolicy(.accessory); a.run()
  }
  func applicationShouldTerminate(_ sender:NSApplication) -> NSApplication.TerminateReply { .terminateCancel }
}
