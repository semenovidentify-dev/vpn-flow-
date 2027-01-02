import ActivityKit
import SwiftUI
import WidgetKit

private typealias Quota = CodexQuotaActivityAttributes
private struct Detail: View {
    let context: ActivityViewContext<Quota>
    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            Label(context.attributes.name, systemImage: "gauge.with.dots.needle.67percent").font(.headline)
            if context.state.fixture { Text("Тест отображения · без данных о лимитах").font(.caption) }
            ForEach(Array(context.state.windows.enumerated()), id: \.offset) { _, window in
                VStack(alignment: .leading, spacing: 3) {
                    HStack { Text(window.name); Spacer(); Text("\(window.remaining)%").monospacedDigit().fontWeight(.semibold) }
                    ProgressView(value: Double(window.remaining), total: 100)
                    if let reset = window.reset { Text(reset.formatted(date: .abbreviated, time: .shortened)).font(.caption2).foregroundStyle(.secondary) }
                }.accessibilityLabel("\(window.name), осталось \(window.remaining) процентов")
            }
            if context.isStale { Text("Данные устарели").font(.caption).foregroundStyle(.secondary) }
            else { Text("Обновлено " + context.state.sampledAt.formatted(date: .omitted, time: .shortened)).font(.caption2).foregroundStyle(.secondary) }
        }.padding(8)
    }
}
private struct CodeMark: View {
    var body: some View { Image(systemName: "chevron.left.forwardslash.chevron.right").accessibilityLabel("Codex") }
}
private struct CompactQuota: View {
    let context: ActivityViewContext<Quota>
    var body: some View {
        if context.state.fixture { Text("Тест").accessibilityLabel("Проверка отображения") }
        else if context.isStale { Text("—").accessibilityLabel("Лимит устарел") }
        else if let window = context.state.windows.first {
            Text("\(window.remaining)%").monospacedDigit().accessibilityLabel("Осталось \(window.remaining) процентов")
        } else { Text("—") }
    }
}
struct CodexQuotaWidget: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: Quota.self) { context in
            Detail(context: context)
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.bottom) { Detail(context: context) }
            } compactLeading: { CodeMark() }
            compactTrailing: { CompactQuota(context: context) }
            minimal: {
                CompactQuota(context: context)
            }
        }
    }
}
@main struct CodexQuotaBundle: WidgetBundle {
    var body: some Widget { CodexQuotaWidget() }
}
