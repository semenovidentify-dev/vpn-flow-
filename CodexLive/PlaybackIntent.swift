import AppIntents
import Foundation

// WidgetKit's LiveActivityIntent executes in the containing application process.
struct NativePlaybackIntent: LiveActivityIntent {
    static var title: LocalizedStringResource = "Управление музыкой"
    static var openAppWhenRun = false
    @Parameter(title: "Действие") var action: String
    @Parameter(title: "Сессия") var session: String?
    init() {}
    init(_ action: String, session: String?) { self.action = action; self.session = session }
    @MainActor func perform() async throws -> some IntentResult {
        #if !ACTIVITY_WIDGET
        MediaCoordinator.shared.send(action, session: session)
        #endif
        return .result()
    }
}
