import AppKit
import SwiftUI
import Darwin

struct Usage: View {
    @ObservedObject var model: Model
    func reset(_ w: CodexWindowQuota) -> String {
        guard let date = w.reset else {return "Сброс неизвестен"}
        let f = DateFormatter()
        f.locale = Locale(identifier:"ru_RU")
        f.dateFormat = Calendar.current.isDateInToday(date) ? "'в' HH:mm" : "d MMM, HH:mm"
        return f.string(from:date)
    }
    var body: some View {
        let windows: [CodexWindowQuota] = model.expired ? [] : (model.snapshot?.windows ?? [])
        Group {
            if windows.isEmpty {
                VStack(spacing:8) {
                    Text("Лимиты Codex").font(.system(size:15,weight:.semibold))
                    Text(model.reading ? "Обновление…" : "Данные недоступны")
                        .font(.system(size:13)).foregroundStyle(.secondary)
                }.frame(maxWidth:.infinity,maxHeight:.infinity)
            } else {
                HStack(alignment:.top,spacing:20) {
                    ForEach(windows.indices,id:\.self) { i in
                        let w = windows[i]
                        VStack(alignment:.leading,spacing:6) {
                            Text(w.windowName).font(.system(size:13,weight:.medium))
                                .foregroundStyle(.secondary)
                            Text("\(w.remaining)%").font(.system(size:32,weight:.semibold,design:.rounded))
                                .monospacedDigit().foregroundStyle(.primary)
                            ProgressView(value:Double(w.remaining),total:100)
                                .tint(w.remaining <= 10 ? .orange : .blue).controlSize(.small)
                            Text(reset(w)).font(.system(size:13,weight:.medium))
                                .foregroundStyle(.secondary).lineLimit(1)
                        }.frame(maxWidth:.infinity,alignment:.leading)
                    }
                }.frame(maxWidth:.infinity,maxHeight:.infinity,alignment:.center)
            }
        }.padding(18).frame(width:model.quotaWidth,height:142)
        .glassEffect(.regular,in:RoundedRectangle(cornerRadius:24,style:.continuous))
        .preferredColorScheme(.dark)

    }
}

struct Setup: View {
    @ObservedObject var model: Model
    let launchSummary: String
    @State private var advanced = false
    var body: some View {
        ScrollView {
            VStack(alignment:.leading,spacing:18) {
                HStack {
                    Text("Island Center").font(.system(size:24,weight:.semibold))
                    Spacer()
                    Text("1.13").font(.system(size:13)).foregroundStyle(.secondary)
                }
                Toggle("Музыка по центру",isOn:Binding(
                    get:{model.mode != .off},
                    set:{on in model.mode = on ? (model.trusted ? .apple : .music) : .off}
                )).toggleStyle(.switch).font(.system(size:15,weight:.medium))
                Toggle("Лимиты Codex при открытии музыки",isOn:$model.quotas)
                    .toggleStyle(.switch).font(.system(size:15,weight:.medium))
                if model.mode != .off {
                    HStack(spacing:8) {
                        Circle().fill(model.anchorReady || model.centered ? Color.green : Color.secondary).frame(width:8,height:8)
                        Text(model.failed ? "Не удалось настроить положение" : (model.anchorReady || model.centered ? "Положение настроено" : "Настраиваю положение…"))
                            .font(.system(size:13)).foregroundStyle(.secondary)
                    }
                }
                Divider()
                DisclosureGroup("Дополнительно",isExpanded:$advanced) {
                    VStack(alignment:.leading,spacing:12) {
                        Picker("Положение",selection:$model.mode) {
                            ForEach(Mode.allCases,id:\.rawValue) { m in Text(m.rawValue).tag(m) }
                        }.pickerStyle(.segmented).labelsHidden()
                        if model.mode == .music {
                            Toggle("Рядом есть системный индикатор",isOn:$model.av)
                            Text("Положение рассчитано по одной музыкальной капсуле на знакомом экране. Доступ к чужому интерфейсу не требуется; её наличие не проверяется.")
                                .font(.caption).foregroundStyle(.secondary)
                        }
                        if model.mode == .size {
                            HStack {
                                TextField("Отступ",text:$model.gapEntry).frame(width:70).onSubmit{model.applyWidth()}
                                Button("−0,5"){model.applyWidth(-0.5)}
                                Button("+0,5"){model.applyWidth(0.5)}
                                Button("Применить"){model.applyWidth()}
                            }
                        }
                        if model.mode == .apple {
                            if !model.trusted {Button("Разрешить доступ",action:model.promptAccess)}
                            else {Button("Проверить заново",action:model.reset)}
                        }
                        Text(model.text).font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                        if !model.coordinates.isEmpty {Text(model.coordinates).font(.caption).foregroundStyle(.secondary)}
                        Text(launchSummary).font(.caption).foregroundStyle(.secondary)
                        if model.mode == .music {
                            Text("Если точная рамка открытого плеера недоступна, панель лимитов располагается приблизительно и скрывается по внешнему или повторному нажатию.")
                                .font(.caption).foregroundStyle(.secondary)
                        }
                    }.padding(.top,8)
                }
                Spacer(minLength:0)
                HStack {
                    Button("Выйти"){NSApp.terminate(nil)}
                    Spacer()
                    Button("Свернуть"){NSApp.keyWindow?.orderOut(nil)}.keyboardShortcut(.defaultAction)
                }
            }.padding(24).frame(maxWidth:.infinity,alignment:.topLeading)
        }.frame(minWidth:380,minHeight:340)
    }
}
@main @MainActor final class CenterApp: NSObject, NSApplicationDelegate {
    private var model: Model?
    private let gate = InstanceGate()
    private var window: NSWindow?
    private static var keepAlive: CenterApp?
    static func main() {
        let application = NSApplication.shared
        let delegate = CenterApp()
        keepAlive = delegate
        application.delegate = delegate
        application.setActivationPolicy(.regular)
        application.run()
    }
    func applicationDidFinishLaunching(_ notification: Notification) {
        signal(SIGPIPE, SIG_IGN)
        Task { @MainActor in
#if TESTING
            if CommandLine.arguments.contains("--no-ax-popup-fixture-ci") {self.startReady([]);return}
#endif
            switch await gate.prepare() {
            case .ready(let versions): startReady(versions)
            case .blocked(let message):
#if TESTING
                if CommandLine.arguments.contains("--gate-ci") {
                    print("GATE_BLOCKED \(message)");fflush(stdout);NSApp.terminate(nil);return
                }
#endif
                let alert = NSAlert()
                alert.messageText = "Island Center не запущен"
                alert.informativeText = message
                alert.addButton(withTitle:"Закрыть")
                NSApp.activate()
                alert.runModal()
                NSApp.terminate(nil)
            }
        }
    }
    private func startReady(_ replaced: [String]) {
        let model = Model()
        self.model = model
        let launchSummary = replaced.isEmpty ? "Запущен один экземпляр." : "Предыдущие версии завершены: " + replaced.joined(separator:", ") + "."
#if TESTING
        if CommandLine.arguments.contains("--gate-ci") {
            print("GATE_READY replaced=\(replaced.joined(separator:","))");fflush(stdout)
        }
#endif
        let menu = NSMenu()
        let main = NSMenuItem()
        menu.addItem(main)
        let submenu = NSMenu()
        submenu.addItem(withTitle:"Настройки",action:#selector(show),keyEquivalent:",").target = self
        submenu.addItem(withTitle:"Завершить Island Center",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        main.submenu = submenu
        NSApp.mainMenu = menu
        let w = NSWindow(contentRect:.init(x:0,y:0,width:400,height:460),styleMask:[.titled,.closable,.miniaturizable,.resizable,.fullSizeContentView],backing:.buffered,defer:false)
        w.title = "Island Center"
        w.titleVisibility = .hidden
        w.isReleasedWhenClosed = false
        w.titlebarAppearsTransparent = true
        w.contentView = NSHostingView(rootView:Setup(model:model,launchSummary:launchSummary).padding(.top,22))
        w.setContentSize(NSSize(width:400,height:460))
        w.minSize = NSSize(width:380,height:340)
        w.center()
        window = w
        model.displaySettings = { [weak self] in self?.show() }
#if TESTING
        // The click-through test must not click our Settings toggles behind
        // the overlay. Place the actual settings window clear of the test card.
        if CommandLine.arguments.contains("--no-ax-popup-fixture-ci") {
            w.setFrameOrigin(NSPoint(x:80,y:100))
        }
#endif
        model.start()
#if TESTING
        if CommandLine.arguments.contains("--gate-ci") {print("MODEL_STARTED");fflush(stdout)}
#endif
        show()
    }
    @objc func show() {
        window?.makeKeyAndOrderFront(nil)
        NSApp.activate()
    }
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool) -> Bool {show();return true}
    func applicationWillTerminate(_ notification: Notification) { model?.cleanup();gate.release() }
}
