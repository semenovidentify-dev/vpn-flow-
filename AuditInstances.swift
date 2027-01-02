import AppKit
import Foundation
let id = "media.semenov.islandcenter"
let apps = NSRunningApplication.runningApplications(withBundleIdentifier:id).filter {!$0.isTerminated}
for a in apps.sorted(by:{$0.processIdentifier < $1.processIdentifier}) {
    guard let url = a.bundleURL else {continue}
    let b = Bundle(url:url)
    let v = b?.object(forInfoDictionaryKey:"CFBundleShortVersionString") as? String ?? "?"
    let build = b?.object(forInfoDictionaryKey:"CFBundleVersion") as? String ?? "?"
    print("INSTANCE version=\(v) build=\(build) pid=\(a.processIdentifier) path=\(url.path)")
    if CommandLine.arguments.contains("--quit") && url.path.hasPrefix("/tmp/center-dupe/") {_ = a.terminate()}
}
if let front = NSWorkspace.shared.frontmostApplication, front.bundleIdentifier == id, let url = front.bundleURL {
    print("FRONT version=\(Bundle(url:url)?.object(forInfoDictionaryKey:"CFBundleShortVersionString") as? String ?? "?") pid=\(front.processIdentifier)")
}
print("COUNT \(apps.count)")
