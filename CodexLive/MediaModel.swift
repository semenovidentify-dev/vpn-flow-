import Foundation
enum MusicAction: String, Hashable { case toggle, next, previous }
struct MusicTrack: Equatable { let title: String; let artist: String; let artwork: Data? }
struct MusicState: Equatable { let track: MusicTrack; let playing: Bool; let progress: Double?; let duration: Double?; let volume: Double? }
struct MusicStatus: Equatable { let online: Bool; let state: MusicState?; let result: Bool? }
