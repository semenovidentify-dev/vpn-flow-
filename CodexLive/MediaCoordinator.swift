import ActivityKit
import AppKit
import Combine
import Foundation

@MainActor final class MediaCoordinator: ObservableObject {
    static let shared = MediaCoordinator()
    let remote = ChromeMediaRemote()
    @Published private(set) var connected = false
    @Published private(set) var message = "Яндекс Музыка не подключена."
    private var subscriptions = Set<AnyCancellable>()
    private let oldKey = "previousIslandFlowHostPath"
    private var updateTask: Task<Void, Never>?
    private var latestQuota: CodexQuotaActivityAttributes.ContentState?
    private init() {
        Publishers.CombineLatest3(remote.$status, remote.$pending, remote.$message)
            .debounce(for: .milliseconds(150), scheduler: RunLoop.main)
            .sink { [weak self] _ in
                Task { @MainActor in
                    guard let self else { return }
                    self.message = self.remote.message
                    self.updateActivity()
                }
            }.store(in: &subscriptions)
    }
    func restoreIfPreviouslyAuthorized() {
        if UserDefaults.standard.string(forKey: oldKey) != nil && ChromeSetup.isCurrentRegistration() {
            connect()
        }
    }
    func connect() {
        guard !connected else { return }
        // User explicitly requested transition. Never compete with a live Island.
        remote.setVisible(true)
        guard remote.listening else {
            remote.setVisible(false)
            message = "Сначала завершите прежний Island Flow, затем повторите подключение."
            return
        }
        do {
            let previous = try ChromeSetup.claimExisting()
            if previous != Bundle.main.executableURL?.path {
                UserDefaults.standard.set(previous, forKey: oldKey)
            }
            connected = true; message = "Связь включена. Откройте Яндекс Музыку в Chrome."
        } catch {
            remote.setVisible(false)
            message = "Не удалось безопасно перенести существующее подключение. Проверьте прежний Island Flow и его расширение."
        }
    }
    func disconnect() {
        var restored = false
        if let previous = UserDefaults.standard.string(forKey: oldKey) {
            do {
                try ChromeSetup.restoreExisting(previous: previous)
                UserDefaults.standard.removeObject(forKey: oldKey)
                restored = true
            } catch {
                message = "Не удалось восстановить старую регистрацию; прежняя запись сохранена. Не меняем чужие настройки."
                return
            }
        }
        remote.setVisible(false)
        connected = false; message = restored ? "Связь отключена. Прежняя регистрация восстановлена." : "Связь отключена. Исходная регистрация неизвестна; файл не изменён."
        updateActivity()
    }
    func current() -> CodexQuotaActivityAttributes.Media? {
        guard connected, let s = remote.status?.state else { return nil }
        let title = String(s.track.title.prefix(160)), artist = String(s.track.artist.prefix(120))
        // WidgetKit activity payload must remain under 4KB. Never embed a
        // full-size image; the original bridge already bounds the thumbnail.
        let art = s.track.artwork.flatMap { $0.count <= 1900 ? $0 : nil }
        return .init(title: title, artist: artist, artwork: art, playing: s.playing, position: s.progress, duration: s.duration, sampledAt: Date(),
                     canToggle: remote.canControl(.toggle), canPrevious: remote.canControl(.previous), canNext: remote.canControl(.next), pending: remote.pending, session: remote.session)
    }
    func rememberQuota(_ state: CodexQuotaActivityAttributes.ContentState) {
        guard !state.fixture else { return }
        var quota = state
        quota.media = nil
        latestQuota = quota
    }
    func bounded(_ state: CodexQuotaActivityAttributes.ContentState) -> CodexQuotaActivityAttributes.ContentState { state.bounded() }
    private func updateActivity() {
        updateTask?.cancel()
        updateTask = Task { @MainActor in
            guard !Task.isCancelled,
                  let activity = Activity<CodexQuotaActivityAttributes>.activities.first(where: { !$0.content.state.fixture }) else { return }
            var state = latestQuota ?? activity.content.state
            state.media = current()
            state = bounded(state)
            let expiry = state.media == nil ? state.sampledAt.addingTimeInterval(900) : Date().addingTimeInterval(20)
            // Do not change quota timestamps when music changes.
            await activity.update(ActivityContent(state: state, staleDate: expiry))
        }
    }
    func send(_ verb: String, session: String?) {
        guard connected, session != nil, session == remote.session,
              let action = MusicAction(rawValue: verb), remote.canControl(action) else { return }
        remote.send(action)
    }
}
