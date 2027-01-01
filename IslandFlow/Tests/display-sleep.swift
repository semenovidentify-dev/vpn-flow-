import AppKit
import Darwin
guard ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted" else{exit(2)}
let app=NSApplication.shared
app.setActivationPolicy(.accessory)
app.finishLaunching()
let nc=NSWorkspace.shared.notificationCenter
for (n,what) in [(NSWorkspace.screensDidSleepNotification,"display sleep"),(NSWorkspace.screensDidWakeNotification,"display wake"),(NSWorkspace.willSleepNotification,"system sleep"),(NSWorkspace.didWakeNotification,"system wake")] {
    _ = nc.addObserver(forName:n,object:nil,queue:.main){_ in print(Date().timeIntervalSince1970,what);fflush(stdout)}
}
print("Observing");fflush(stdout)
app.run()
