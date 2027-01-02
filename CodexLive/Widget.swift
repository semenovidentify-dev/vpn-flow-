import ActivityKit
import AppKit
import AppIntents
import SwiftUI
import WidgetKit

private typealias Quota = CodexQuotaActivityAttributes
private struct Detail: View {
    let context: ActivityViewContext<Quota>
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if context.state.fixture {
                Label("Тест",systemImage:"checkmark.circle").font(.headline)
                Text("Тест отображения · без данных о лимитах").font(.caption)
            } else {
                if let media = context.state.media {
                    MediaDetail(media: media, stale: context.isStale)
                } else {
                    Label("Яндекс Музыка", systemImage: "music.note").font(.headline)
                    Text("Нет текущего трека").font(.caption).foregroundStyle(.secondary)
                }
                Divider()
                Label("Codex", systemImage: "chevron.left.forwardslash.chevron.right").font(.headline)
                if context.state.windows.isEmpty {
                    Text("Лимиты пока недоступны").font(.caption).foregroundStyle(.secondary)
                } else {
                    ForEach(Array(context.state.windows.enumerated()), id: \.offset) { _, window in
                        VStack(alignment: .leading, spacing: 3) {
                            HStack {
                                Text(window.name)
                                Spacer()
                                Text("\(window.remaining)%").monospacedDigit().fontWeight(.semibold)
                            }
                            ProgressView(value: Double(window.remaining), total: 100)
                            if let reset = window.reset {
                                Text("Сброс " + reset.formatted(date: .abbreviated, time: .shortened)).font(.caption2).foregroundStyle(.secondary)
                            }
                        }.accessibilityLabel("\(window.name), осталось \(window.remaining) процентов")
                    }
                    if Date().timeIntervalSince(context.state.sampledAt) > 900 {
                        Text("Лимиты устарели").font(.caption).foregroundStyle(.secondary)
                    }
                }
            }
        }.padding(8)
    }
}
private struct MediaDetail: View {
    let media: Quota.Media
    let stale: Bool
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 10) {
                if let art = media.artwork, let image = NSImage(data: art) {
                    Image(nsImage: image).resizable().aspectRatio(contentMode: .fill).frame(width: 44, height: 44).clipShape(RoundedRectangle(cornerRadius: 7))
                }
                VStack(alignment: .leading, spacing: 2) {
                    Text(media.title).font(.headline).lineLimit(1)
                    Text(media.artist).font(.caption).foregroundStyle(.secondary).lineLimit(1)
                }
                Spacer(minLength: 0)
                if stale { Image(systemName: "clock.badge.exclamationmark").accessibilityLabel("Музыка устарела") }
            }
            if let position = media.position, let duration = media.duration, duration > 0, position <= duration {
                if media.playing && !stale {
                    let start = media.sampledAt.addingTimeInterval(-position)
                    let end = start.addingTimeInterval(duration)
                    ProgressView(timerInterval: start...end, countsDown: false)
                } else { ProgressView(value: position, total: duration) }
            }
            HStack(spacing: 24) {
                Spacer()
                Button(intent: NativePlaybackIntent("previous", session: media.session)) {
                    Image(systemName: "backward.fill").font(.title3).accessibilityLabel("Предыдущий")
                }.buttonStyle(.plain).disabled(stale || !media.canPrevious || media.pending)
                Button(intent: NativePlaybackIntent("toggle", session: media.session)) {
                    Image(systemName: media.playing ? "pause.fill" : "play.fill").font(.title2).accessibilityLabel(media.playing ? "Пауза" : "Воспроизвести")
                }.buttonStyle(.plain).disabled(stale || !media.canToggle || media.pending)
                Button(intent: NativePlaybackIntent("next", session: media.session)) {
                    Image(systemName: "forward.fill").font(.title3).accessibilityLabel("Следующий")
                }.buttonStyle(.plain).disabled(stale || !media.canNext || media.pending)
                Spacer()
            }
        }
    }
}
private struct CodeMark: View {
    var body: some View { Image(systemName: "chevron.left.forwardslash.chevron.right").accessibilityLabel("Codex") }
}
private struct CompactQuota: View {
    let context: ActivityViewContext<Quota>
    var body: some View {
        if context.state.fixture { Text("Тест").accessibilityLabel("Проверка отображения") }
        else if let window = context.state.windows.first, Date().timeIntervalSince(context.state.sampledAt) <= 900 {
            Text("\(window.remaining)%").monospacedDigit().accessibilityLabel("Codex осталось \(window.remaining) процентов")
        } else { Text("—").accessibilityLabel("Лимит неизвестен") }
    }
}
struct CodexQuotaWidget: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: Quota.self) { context in
            Detail(context: context)
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.bottom) { Detail(context: context) }
            } compactLeading: {
                if let media = context.state.media {
                    HStack(spacing: 4) {
                        if let art = media.artwork, let image = NSImage(data: art) {
                            Image(nsImage:image).resizable().aspectRatio(contentMode:.fill).frame(width:16,height:16).clipShape(RoundedRectangle(cornerRadius:3))
                        }
                        Text(media.title).lineLimit(1)
                    }
                } else { CodeMark() }
            } compactTrailing: { CompactQuota(context: context) }
            minimal: {
                CompactQuota(context: context)
            }
        }
    }
}
@main struct CodexQuotaBundle: WidgetBundle {
    var body: some Widget { CodexQuotaWidget() }
}
