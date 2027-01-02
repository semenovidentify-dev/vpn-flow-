import ActivityKit
import AppKit
import SwiftUI
import UniformTypeIdentifiers

@MainActor final class QuotaController: ObservableObject {
    typealias Attributes = CodexQuotaActivityAttributes
    @Published var snapshot: Attributes.ContentState?
    @Published var status = "Сначала проверим доступность Codex."
    @Published var isError = false
    @Published var active = false
    @Published var testActive = false
    @Published var busy = false
    @Published var autoRefresh = true
    @Published var sourceLabel = "Поиск Codex CLI…"
    @Published var activityDetails = "Ещё не проверено"
    private var selectedSource: CodexQuotaReader.Source?
    private var timer: Task<Void, Never>?

    func setStatus(_ text: String, error: Bool = false) {
        status = text; isError = error
    }
    func restore() async {
        readActivityStatus()
        if let a = Activity<Attributes>.activities.first {
            active = true
            testActive = a.content.state.fixture
            snapshot = testActive ? nil : a.content.state
            if !testActive { MediaCoordinator.shared.rememberQuota(a.content.state) }
            setStatus(testActive ? "Тестовая Live Activity уже запущена." : "Live Activity уже запущена.")
        }
        let source = await Task.detached(priority: .utility) { CodexQuotaReader.discover() }.value
        if selectedSource == nil {
            selectedSource = source
            sourceLabel = source?.label ?? "Codex CLI не найден"
        }
        schedule()
    }
    func chooseCLI() {
        let picker = NSOpenPanel()
        picker.title = "Выберите установленный ChatGPT или Codex"
        picker.message = "Можно выбрать официальное приложение .app либо установленный исполняемый файл codex."
        picker.directoryURL = URL(fileURLWithPath: "/Applications", isDirectory: true)
        picker.canChooseFiles = true
        picker.canChooseDirectories = false
        picker.allowsMultipleSelection = false
        picker.allowedContentTypes = [.applicationBundle, .unixExecutable, .data]
        picker.begin { [weak self] response in
            guard response == .OK, let url = picker.url else { return }
            Task { @MainActor in
                guard let self else { return }
                let candidate = await Task.detached(priority: .utility) { CodexQuotaReader.validateSelected(url) }.value
                if let candidate {
                    self.selectedSource = candidate
                    self.sourceLabel = candidate.label
                    self.setStatus("Источник выбран. Нажмите «Проверить лимиты».")
                } else {
                    self.setStatus("Не найден подходящий Codex CLI в выбранном файле. Выберите официальный ChatGPT/Codex или codex, установленный из официального источника.", error: true)
                }
            }
        }
    }
    func readActivityStatus() {
        let allowed = ActivityAuthorizationInfo().areActivitiesEnabled
        let widget = Bundle.main.builtInPlugInsURL?.appendingPathComponent("CodexQuotaActivity.appex")
        let widgetExists = widget.map { FileManager.default.fileExists(atPath: $0.path) } ?? false
        let flag = Bundle.main.object(forInfoDictionaryKey:"NSSupportsLiveActivities") as? Bool ?? false
        let activities = Activity<Attributes>.activities
        let state = activities.first.map { String(describing:$0.activityState) } ?? "нет"
        activityDetails = "Разрешение ActivityKit: \(allowed ? "да" : "нет")\nРасширение WidgetKit: \(widgetExists ? "встроено" : "нет")\nNSSupportsLiveActivities: \(flag ? "да" : "нет")\nАктивностей: \(activities.count); состояние: \(state)"
        active = !activities.isEmpty
        testActive = activities.first?.content.state.fixture ?? false
    }
    func schedule() {
        timer?.cancel(); timer = nil
        guard active && !testActive && autoRefresh else { return }
        timer = Task { [weak self] in
            while !Task.isCancelled {
                do { try await Task.sleep(for: .seconds(600)) } catch { return }
                guard let self, self.active && !self.testActive && self.autoRefresh else { return }
                guard !Activity<Attributes>.activities.isEmpty else {
                    self.active = false
                    self.setStatus("Система завершила Live Activity.")
                    return
                }
                if !self.busy { await self.refresh(start: false) }
            }
        }
    }
    private func authorizationCheck() -> Bool {
        guard ActivityAuthorizationInfo().areActivitiesEnabled else {
            setStatus("macOS не разрешает Live Activities для этого приложения. Проверьте системные настройки Live Activities и подпись приложения.", error: true)
            readActivityStatus(); return false
        }
        return true
    }
    private func reportActivityError(_ error: Error) {
        setStatus("macOS отклонила Live Activity.\n\(error.localizedDescription)\n\(String(describing: error))", error: true)
        readActivityStatus()
    }
    private func show(_ state: Attributes.ContentState, test: Bool) async throws {
        var merged = state
        if !test {
            MediaCoordinator.shared.rememberQuota(state)
            merged.media = MediaCoordinator.shared.current()
            merged.quotaAvailable = !merged.windows.isEmpty
            merged = MediaCoordinator.shared.bounded(merged)
        }
        let expiry = merged.media != nil ? Date().addingTimeInterval(20) : Date().addingTimeInterval(test ? 300 : 900)
        let content = ActivityContent(state: merged, staleDate: expiry)
        // Re-use only this application's activities, and only the one of the
        // same kind. End any old test before switching to actual quota.
        for activity in Activity<Attributes>.activities where activity.content.state.fixture != test {
            await activity.end(nil, dismissalPolicy: .immediate)
        }
        if let activity = Activity<Attributes>.activities.first(where: { $0.content.state.fixture == test }) {
            await activity.update(content)
        } else {
            _ = try Activity<Attributes>.request(attributes: .init(name: test ? "Codex · тест" : "Island Flow"), content: content, pushType: nil)
        }
        readActivityStatus()
        setStatus(test ? "ActivityKit приняла тест. Ищите «Тест» в строке меню macOS. Никаких лимитов не читали." : "Системная активность Island Flow запущена. Музыка и лимиты отображаются внутри одной активности.")
        schedule()
    }
    func startCombined() async {
        guard !busy, authorizationCheck() else { return }
        busy = true
        do {
            // Start one native surface even when Codex has not returned data.
            // No fabricated quota: the widget explicitly shows unavailable.
            let state = snapshot ?? Attributes.ContentState(windows: [], sampledAt: Date(timeIntervalSince1970:0), fixture: false)
            try await show(state, test: false)
        } catch { reportActivityError(error) }
        busy = false
        // Explicit start also asks for the locally authorised Codex limits.
        await refresh(start: false)
    }
    func testActivity() async {
        guard !busy, authorizationCheck() else { return }
        busy = true; defer { busy = false }
        do {
            try await show(.init(windows: [], sampledAt: Date(), fixture: true), test: true)
        } catch { reportActivityError(error) }
    }
    func refresh(start: Bool) async {
        guard !busy else { return }
        if start && !authorizationCheck() { return }
        busy = true; defer { busy = false }
        setStatus("Проверяю лимиты через официальный Codex CLI…")
        if selectedSource == nil {
            selectedSource = await Task.detached(priority: .utility) { CodexQuotaReader.discover() }.value
            sourceLabel = selectedSource?.label ?? "Codex CLI не найден"
        }
        guard let source = selectedSource else {
            setStatus("Codex CLI не найден. Нажмите «Выбрать приложение или CLI». Тестовая Live Activity работает независимо от Codex.", error: true)
            return
        }
        let result: CodexQuotaResult = await withCheckedContinuation { continuation in
            CodexQuotaReader.read(source: source) { continuation.resume(returning: $0) }
        }
        switch result {
        case .unavailable(let reason):
            setStatus(reason + "\nПроверьте авторизацию в официальном Codex. Последний снимок не заменён вымышленными цифрами.", error: true)
        case .available(let s):
            let state = Attributes.ContentState(windows: s.windows.map { .init(remaining: $0.remaining, minutes: $0.minutes, reset: $0.reset) }, sampledAt: Date(), fixture: false)
            snapshot = state
            if start || Activity<Attributes>.activities.contains(where: { !$0.content.state.fixture }) {
                do { try await show(state, test: false) } catch { reportActivityError(error) }
            } else {
                setStatus("Лимиты получены. Нажмите «Показать лимиты в Live Activity».")
            }
        }
    }
    func stop() async {
        timer?.cancel(); timer = nil
        for activity in Activity<Attributes>.activities { await activity.end(nil, dismissalPolicy: .immediate) }
        readActivityStatus()
        setStatus("Live Activity завершена.")
    }
    func testFixture() async {
        let env = ProcessInfo.processInfo.environment
        guard env["GITHUB_ACTIONS"] == "true", env["RUNNER_ENVIRONMENT"] == "github-hosted",
              CommandLine.arguments.contains("--activity-fixture-ci") else { return }
        do {
            let state = Attributes.ContentState(windows: [], sampledAt: Date(), fixture: true)
            let activity = try Activity<Attributes>.request(attributes: .init(name: "Codex · тест"), content: ActivityContent(state: state, staleDate: Date().addingTimeInterval(60)), pushType: nil)
            await activity.update(ActivityContent(state: state, staleDate: Date().addingTimeInterval(60)))
            await activity.end(nil, dismissalPolicy: .immediate)
            print("PASS ActivityKit actual request/update/end, no account queried")
            exit(0)
        } catch {
            print("FAIL ActivityKit runtime: \(error.localizedDescription)")
            exit(7)
        }
    }
}

struct HostView: View {
    @StateObject private var quota = QuotaController()
    @StateObject private var media = MediaCoordinator.shared
    @State private var showDiagnostics = true
    @State private var sipStatus = "Не проверено"
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Label("Codex Live", systemImage: "gauge.with.dots.needle.67percent").font(.largeTitle.weight(.semibold))
                Text("Одна системная Live Activity: музыка и Codex").font(.title2)
                VStack(alignment: .leading, spacing: 8) {
                    Text("Музыка").font(.headline)
                    Text(media.message).font(.body).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                    if media.connected {
                        Button("Отключить и вернуть старый Island Flow") { media.disconnect() }
                    } else {
                        Button("Подключить существующее расширение Яндекс Музыки") { media.connect() }
                        Text("Сначала завершите прежний Island Flow. Это перенесёт только уже настроенный локальный Chrome Native Messaging host; расширение не меняется.").font(.body).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                    }
                }
                VStack(alignment: .leading, spacing: 8) {
                    Text("Источник лимитов").font(.headline)
                    Text(quota.sourceLabel).font(.body).foregroundStyle(.secondary)
                    Button("Выбрать приложение или CLI…") { quota.chooseCLI() }.disabled(quota.busy)
                    Link("Официальный Codex CLI", destination: URL(string:"https://developers.openai.com/codex/cli")!)
                }
                Divider()
                if let snapshot = quota.snapshot {
                    ForEach(Array(snapshot.windows.enumerated()), id: \.offset) { _, window in
                        VStack(alignment: .leading, spacing: 5) {
                            HStack { Text(window.name); Spacer(); Text("\(window.remaining)% осталось").monospacedDigit().fontWeight(.semibold) }
                            ProgressView(value: Double(window.remaining), total: 100)
                            if let reset = window.reset { Text("Сброс: " + reset.formatted(date: .abbreviated, time: .shortened)).foregroundStyle(.secondary) }
                        }.font(.title3)
                    }
                    Text("Снимок: " + snapshot.sampledAt.formatted(date: .abbreviated, time: .shortened)).foregroundStyle(.secondary)
                }
                if quota.busy { ProgressView().controlSize(.small) }
                Label {
                    Text(quota.status).font(.body.weight(.medium)).fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
                } icon: {
                    Image(systemName: quota.isError ? "exclamationmark.triangle.fill" : "info.circle")
                }.foregroundStyle(quota.isError ? Color.red : Color.primary)
                VStack(alignment: .leading, spacing: 12) {
                    Button("Проверить лимиты") { Task { await quota.refresh(start: false) } }.disabled(quota.busy)
                    Button("Запустить одну Live Activity") { Task { await quota.startCombined() } }
                        .buttonStyle(.borderedProminent).disabled(quota.busy)
                    Button("Проверить системное отображение (тест)") { Task { await quota.testActivity() } }.disabled(quota.busy)
                    if quota.active { Button("Завершить Live Activity") { Task { await quota.stop() } }.disabled(quota.busy) }
                }.controlSize(.large).font(.body)
                Toggle("Обновлять каждые 10 минут, пока приложение работает", isOn: $quota.autoRefresh)
                    .onChange(of: quota.autoRefresh) { _, _ in quota.schedule() }
                Divider()
                DisclosureGroup("Диагностика системы", isExpanded: $showDiagnostics) {
                    VStack(alignment: .leading, spacing: 8) {
                        Text(ProcessInfo.processInfo.operatingSystemVersionString)
                        #if arch(arm64)
                        Text("Архитектура приложения: arm64")
                        #else
                        Text("Архитектура приложения: x86_64")
                        #endif
                        Text(quota.activityDetails).fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
                        Text("На Mac без Dynamic Island Apple размещает Live Activity в строке меню. Подтверждённого публичного API для принудительного центра нет. Для вашего build 26C91 подтверждения центра нет: сторонние эксперименты документируют только 26C5035r/26C5047e; внешние мониторы без выреза не проверены. Мы не меняем SIP и системные процессы.").fixedSize(horizontal: false, vertical: true).foregroundStyle(.secondary)
                        Button("Обновить статус ActivityKit") { quota.readActivityStatus() }
                        HStack {
                            Text("SIP: " + sipStatus)
                            Button("Проверить") {
                                Task {
                                    sipStatus = await Task.detached(priority: .utility) { SystemDiagnostics.readSIP() }.value
                                }
                            }
                        }
                        Text("Только чтение. Никаких изменений системных настроек.").foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                    }.font(.body).padding(.top,8)
                }
                Text("macOS определяет место и время показа. На Mac без Dynamic Island активность появляется в строке меню. Чтобы избежать дублирования, можно штатно скрыть встроенное «Исполняется» в системных настройках. Читаем только данные Яндекс Музыки через ваш уже настроенный bridge и лимиты авторизованного Codex CLI.").font(.body).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }.padding(28).frame(maxWidth: .infinity, alignment: .leading)
        }.frame(minWidth: 530, minHeight: 470).task { await quota.restore(); media.restoreIfPreviouslyAuthorized(); await quota.testFixture() }
    }
}
private enum SystemDiagnostics {
    static func readSIP() -> String {
        let p = Process(), pipe = Pipe()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/csrutil")
        p.arguments = ["status"]
        p.standardOutput = pipe; p.standardError = FileHandle.nullDevice
        do {
            try p.run()
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            p.waitUntilExit()
            guard p.terminationStatus == 0, data.count < 4096,
                  let s = String(data: data, encoding: .utf8) else { return "Неизвестен" }
            let lower = s.lowercased()
            if lower.contains("custom configuration") { return "Особая конфигурация" }
            if lower.contains("status: enabled") { return "Включён" }
            if lower.contains("status: disabled") { return "Выключен" }
            return "Неизвестен"
        } catch { return "Неизвестен" }
    }
}
@main struct CodexLiveApp: App {
    init() {
        if let origin = CommandLine.arguments.dropFirst().first, origin.hasPrefix("chrome-extension://") {
            ChromeNativeHost.run(origin: origin)
        }
        if CommandLine.arguments.contains("--self-test") {
            CodexQuotaReader.selfTest(); CodexQuotaReader.hostedFixture(); exit(0)
        }
    }
    var body: some Scene {
        WindowGroup("Codex Live") { HostView() }.defaultSize(width: 650, height: 700)
    }
}
