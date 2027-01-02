import ActivityKit
import AppKit
import SwiftUI

@MainActor final class QuotaController: ObservableObject {
    typealias Attributes = CodexQuotaActivityAttributes
    @Published var snapshot: Attributes.ContentState?
    @Published var status = "Запустите Live Activity после проверки лимита."
    @Published var active = false
    @Published var busy = false
    @Published var autoRefresh = true
    private var timer: Task<Void, Never>?

    func restore() {
        let a = Activity<Attributes>.activities.first
        active = a != nil
        snapshot = a?.content.state
        if let a {
            status = "Live Activity уже запущена."
            if a.content.state.fixture { status = "Тестовая Live Activity." }
        }
        schedule()
    }
    func schedule() {
        timer?.cancel()
        timer = nil
        guard active && autoRefresh else { return }
        timer = Task { [weak self] in
            while !Task.isCancelled {
                do { try await Task.sleep(for: .seconds(600)) } catch { return }
                guard let self, self.active && self.autoRefresh else { return }
                guard !Activity<Attributes>.activities.isEmpty else {
                    self.active = false
                    self.status = "Система завершила Live Activity."
                    return
                }
                if !self.busy { await self.refresh(start: false) }
            }
        }
    }
    func refresh(start: Bool) async {
        guard !busy else { return }
        busy = true
        defer { busy = false }
        let result: CodexQuotaResult = await withCheckedContinuation { continuation in
            CodexQuotaReader.read { continuation.resume(returning: $0) }
        }
        switch result {
        case .unavailable(let reason):
            status = reason + " Последний снимок не заменён вымышленными цифрами."
        case .available(let s):
            let state = Attributes.ContentState(windows: s.windows.map { .init(remaining: $0.remaining, minutes: $0.minutes, reset: $0.reset) }, sampledAt: Date(), fixture: false)
            snapshot = state
            do {
                let content = ActivityContent(state: state, staleDate: Date().addingTimeInterval(900))
                if let activity = Activity<Attributes>.activities.first {
                    await activity.update(content)
                    active = true
                    status = "Лимиты обновлены."
                } else if start {
                    guard ActivityAuthorizationInfo().areActivitiesEnabled else {
                        status = "Live Activities отключены системой."
                        return
                    }
                    _ = try Activity<Attributes>.request(attributes: .init(name: "Codex"), content: content, pushType: nil)
                    active = true
                    status = "Системная Live Activity запущена."
                } else {
                    active = false
                    status = "Лимиты получены. Нажмите «Показать Live Activity»."
                }
                scheduleIfNeeded()
            } catch {
                active = false
                status = "Система отклонила Live Activity: " + error.localizedDescription
            }
        }
    }
    private func scheduleIfNeeded() {
        if timer == nil || !active { schedule() }
    }
    func stop() async {
        timer?.cancel()
        timer = nil
        for activity in Activity<Attributes>.activities {
            await activity.end(nil, dismissalPolicy: .immediate)
        }
        active = false
        status = "Live Activity завершена."
    }
    func testFixture() async {
        let env = ProcessInfo.processInfo.environment
        guard env["GITHUB_ACTIONS"] == "true", env["RUNNER_ENVIRONMENT"] == "github-hosted",
              CommandLine.arguments.contains("--activity-fixture-ci") else { return }
        do {
            let state = Attributes.ContentState(windows: [.init(remaining: 70, minutes: 300, reset: nil), .init(remaining: 40, minutes: 10080, reset: nil)], sampledAt: Date(), fixture: true)
            let activity = try Activity<Attributes>.request(attributes: .init(name: "Codex · тест"), content: ActivityContent(state: state, staleDate: Date().addingTimeInterval(60)), pushType: nil)
            await activity.update(ActivityContent(state: .init(windows: [.init(remaining: 60, minutes: 300, reset: nil)], sampledAt: Date(), fixture: true), staleDate: Date().addingTimeInterval(60)))
            await activity.end(nil, dismissalPolicy: .immediate)
            print("PASS ActivityKit actual request/update/end, synthetic values only")
            exit(0)
        } catch {
            print("FAIL ActivityKit runtime: \(error.localizedDescription)")
            exit(7)
        }
    }
}

struct HostView: View {
    @StateObject private var quota = QuotaController()
    @State private var showDiagnostics = false
    @State private var sipStatus = "Не проверено"
    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Label("Codex", systemImage: "gauge.with.dots.needle.67percent").font(.title2.weight(.semibold))
            Text("Системная Live Activity").font(.headline)
            if let snapshot = quota.snapshot {
                ForEach(Array(snapshot.windows.enumerated()), id: \.offset) { _, window in
                    VStack(alignment: .leading) {
                        HStack { Text(window.name); Spacer(); Text("\(window.remaining)% осталось").monospacedDigit() }
                        ProgressView(value: Double(window.remaining), total: 100)
                        if let reset = window.reset { Text(reset.formatted(date: .abbreviated, time: .shortened)).font(.caption).foregroundStyle(.secondary) }
                    }
                }
                Text("Снимок: " + snapshot.sampledAt.formatted(date: .abbreviated, time: .shortened)).font(.caption).foregroundStyle(.secondary)
            }
            Text(quota.status).font(.callout).foregroundStyle(.secondary)
            Toggle("Автообновление каждые 10 минут, пока приложение работает", isOn: $quota.autoRefresh)
                .onChange(of: quota.autoRefresh) { _, _ in quota.schedule() }
            HStack {
                Button(quota.active ? "Обновить" : "Показать Live Activity") { Task { await quota.refresh(start: !quota.active) } }
                    .buttonStyle(.borderedProminent).disabled(quota.busy)
                Button("Проверить лимиты") { Task { await quota.refresh(start: false) } }.disabled(quota.busy)
                if quota.active { Button("Завершить") { Task { await quota.stop() } }.disabled(quota.busy) }
            }
            DisclosureGroup("Диагностика системы", isExpanded: $showDiagnostics) {
                VStack(alignment: .leading, spacing: 5) {
                    Text("macOS " + ProcessInfo.processInfo.operatingSystemVersionString)
                    #if arch(arm64)
                    Text("Архитектура приложения: arm64")
                    #else
                    Text("Архитектура приложения: x86_64")
                    #endif
                    Text("ActivityKit: доступен в SDK 27.3")
                    Text(ActivityAuthorizationInfo().areActivitiesEnabled ? "Live Activities разрешены системой" : "Live Activities не разрешены системой")
                    HStack {
                        Text("SIP: " + sipStatus)
                        Button("Проверить") {
                            Task {
                                let result = await Task.detached(priority: .utility) { SystemDiagnostics.readSIP() }.value
                                sipStatus = result
                            }
                        }
                    }
                    Text("Только чтение. Никаких изменений системных настроек.").foregroundStyle(.secondary)
                }.font(.caption)
            }
            Text("Только локальный авторизованный Codex CLI. Система определяет место и время показа. Без доступа к перепискам, API-ключам или уведомлениям.").font(.caption).foregroundStyle(.secondary)
        }.padding(24).frame(minWidth: 450, maxWidth: 520)
            .task { quota.restore(); await quota.testFixture() }
    }
}
private enum SystemDiagnostics {
    static func readSIP() -> String {
        let p = Process(), pipe = Pipe()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/csrutil")
        p.arguments = ["status"]
        p.standardOutput = pipe
        p.standardError = FileHandle.nullDevice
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
        if CommandLine.arguments.contains("--self-test") {
            CodexQuotaReader.selfTest()
            CodexQuotaReader.hostedFixture()
            exit(0)
        }
    }
    var body: some Scene {
        WindowGroup("Codex Live") { HostView() }.windowResizability(.contentSize)
    }
}
