import ActivityKit
import Foundation

struct CodexQuotaActivityAttributes: ActivityAttributes {
    struct Window: Codable, Hashable {
        let remaining: Int
        let minutes: Int?
        let reset: Date?
        var name: String {
            guard let minutes else { return "Лимит" }
            if minutes % 1440 == 0 { return "\(minutes / 1440) дн." }
            if minutes % 60 == 0 { return "\(minutes / 60) ч." }
            return "\(minutes) мин."
        }
    }
    struct ContentState: Codable, Hashable {
        let windows: [Window]
        let sampledAt: Date
        let fixture: Bool
    }
    let name: String
}
