import Foundation

enum QuotaData {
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
    struct Media: Codable, Hashable {
        let title: String
        let artist: String
        let artwork: Data?
        let playing: Bool
        let position: Double?
        let duration: Double?
        let sampledAt: Date
        let canToggle: Bool
        let canPrevious: Bool
        let canNext: Bool
        let pending: Bool
        let session: String?
    }
    struct ContentState: Codable, Hashable {
        let windows: [Window]
        let sampledAt: Date
        let fixture: Bool
        var media: Media? = nil
        var quotaAvailable: Bool? = nil
        func bounded() -> Self {
            var result = self
            if let bytes = try? JSONEncoder().encode(result).count, bytes <= 3600 { return result }
            if let m = result.media {
                result.media = .init(title: String(m.title.prefix(120)), artist: String(m.artist.prefix(90)), artwork: nil, playing: m.playing, position: m.position, duration: m.duration, sampledAt: m.sampledAt, canToggle: m.canToggle, canPrevious: m.canPrevious, canNext: m.canNext, pending: m.pending, session: m.session)
            }
            return result
        }
    }
}
