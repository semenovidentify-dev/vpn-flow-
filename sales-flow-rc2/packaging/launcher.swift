import AppKit
import Foundation

// A real ARM64 app executable for LaunchServices. The daemon owns the local UI.
let launcher = Process()
let pipe = Pipe()
let path = Bundle.main.bundleURL.appendingPathComponent("Contents/Resources/salesflowd/salesflowd")
launcher.executableURL = path
launcher.arguments = ["open"]
launcher.standardError = pipe
launcher.standardOutput = pipe
func fail(_ message: String) -> Never {
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)
    app.activate(ignoringOtherApps: true)
    let alert = NSAlert()
    alert.alertStyle = .critical
    alert.messageText = "Не удалось открыть Sales Flow Server Lab"
    alert.informativeText = message + "\nЛоги: ~/Library/Application Support/SalesFlowServerLab/logs/"
    alert.addButton(withTitle: "Закрыть")
    alert.runModal()
    exit(1)
}
do {
    try launcher.run()
    let data = pipe.fileHandleForReading.readDataToEndOfFile()
    launcher.waitUntilExit()
    if launcher.terminationStatus != 0 {
        fail(String(data: data, encoding: .utf8) ?? "Ошибка запуска службы")
    }
} catch {
    fail(error.localizedDescription)
}
