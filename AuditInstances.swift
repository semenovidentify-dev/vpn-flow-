import AppKit
import Foundation
let apps = NSRunningApplication.runningApplications(withBundleIdentifier:"media.semenov.islandcenter").filter {!$0.isTerminated}
for a in apps.sorted(by:{$0.processIdentifier < $1.processIdentifier}) {
    guard let url = a.bundleURL else {continue}
    let b = Bundle(url:url)
    let v = b?.object(forInfoDictionaryKey:"CFBundleShortVersionString") as? String ?? "?"
    print("INSTANCE version=\(v) pid=\(a.processIdentifier) path=\(url.path)")
    if CommandLine.arguments.contains("--quit") && (url.path.hasPrefix("/tmp/center-upgrade/") || url.path.hasPrefix("/private/tmp/center-upgrade/")) {_ = a.terminate()}
}
print("COUNT \(apps.count)")
