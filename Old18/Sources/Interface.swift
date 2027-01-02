import AppKit
import SwiftUI
import Darwin

struct Usage: View {
    @ObservedObject var model: Model
    func tint(_ w: CodexWindowQuota) -> Color {
        if model.error != nil {return .gray}
        return w.remaining <= 10 ? .orange : (w.minutes == 300 ? .mint : .cyan)
    }
    func reset(_ w: CodexWindowQuota) -> String {
        guard let date = w.reset else {return "Сброс неизвестен"}
        let f = DateFormatter()
        f.locale = Locale(identifier:"ru_RU")
        f.dateFormat = Calendar.current.isDateInToday(date) ? "'в' HH:mm" : "d MMM, HH:mm"
        return f.string(from:date)
    }
    @ViewBuilder func ring(_ w: CodexWindowQuota) -> some View {
        ZStack {
            Circle().stroke(.white.opacity(0.18),lineWidth:2)
            Circle().trim(from:0,to:CGFloat(w.remaining)/100).stroke(tint(w),style:.init(lineWidth:2,lineCap:.round)).rotationEffect(.degrees(-90))
        }.frame(width:12,height:12)
    }
    var body: some View {
        let windows: [CodexWindowQuota] = model.expired ? [] : (model.snapshot?.windows ?? [])
        VStack(alignment:.leading,spacing:10) {
            HStack {
                Text("Codex").font(.system(size:15,weight:.semibold))
                Spacer()
                Button(action:model.loadQuota){Image(systemName:"arrow.clockwise").font(.system(size:12,weight:.medium))}.disabled(model.reading).help("Обновить лимиты")
            }.buttonStyle(.plain)
            if windows.isEmpty {
                Text(model.error ?? (model.reading ? "Запрашиваю данные…" : "Лимиты пока недоступны")).font(.system(size:13)).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
            } else {
                HStack(alignment:.top,spacing:18) {
                    ForEach(windows.indices,id:\.self) { i in
                        let w = windows[i]
                        VStack(alignment:.leading,spacing:4) {
                            Text(w.windowName).font(.system(size:11,weight:.medium)).foregroundStyle(.secondary)
                            Text("\(w.remaining)%").font(.system(size:24,weight:.semibold,design:.rounded)).monospacedDigit()
                            ProgressView(value:Double(w.remaining),total:100).tint(tint(w)).controlSize(.small)
                            Text(reset(w)).font(.system(size:11)).foregroundStyle(.secondary).lineLimit(1)
                        }.frame(maxWidth:.infinity,alignment:.leading)
                    }
                }
            }
            Spacer(minLength:0)
        }.padding(16).frame(width:model.quotaWidth,height:142,alignment:.topLeading)
        .glassEffect(.regular,in:RoundedRectangle(cornerRadius:24,style:.continuous))
        .preferredColorScheme(.dark)
        .contextMenu {
            Button("Настройки"){model.displaySettings?()}
            Button("Обновить лимиты"){model.loadQuota()}
            Button("Завершить Island Center"){ NSApp.terminate(nil) }
        }
    }
}

struct Setup: View {
    @ObservedObject var model: Model
    let launchSummary: String
    @State private var showLaunchDetails = false
    var body: some View {
        ScrollView {
        VStack(alignment:.leading,spacing:18) {
            HStack(spacing:12) {
                Image(systemName:"capsule.fill").font(.system(size:24))
                    .overlay(Image(systemName:"waveform").font(.system(size:11,weight:.bold)).foregroundStyle(Color(nsColor:.windowBackgroundColor)))
                VStack(alignment:.leading,spacing:3) {
                    Text("Island Center").font(.system(size:23,weight:.semibold))
                    Text("Версия \(Bundle.main.object(forInfoDictionaryKey:"CFBundleShortVersionString") as? String ?? "?") · сборка \(Bundle.main.object(forInfoDictionaryKey:"CFBundleVersion") as? String ?? "?")")
                        .font(.system(size:13)).foregroundStyle(.secondary)
                }
            }
            Text(model.trusted ? "Доступ к интерфейсу Apple: есть" : "Доступ к интерфейсу Apple: не подтверждён")
                .font(.system(size:13,weight:.medium)).foregroundStyle(model.trusted ? Color.secondary : Color.orange)
            DisclosureGroup("Запуск и расположение",isExpanded:$showLaunchDetails) {
                VStack(alignment:.leading,spacing:5) {
                    Text(launchSummary)
                    Text(Bundle.main.bundleURL.path).textSelection(.enabled)
                    Text("Разрешение проверяется для текущей подписи. При локальной пересборке macOS может не сохранить его.")
                }.font(.system(size:12)).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
            }.font(.system(size:12))
            Picker("Положение",selection:$model.mode) {
                ForEach(Mode.allCases,id:\.rawValue) { m in Text(m.rawValue).tag(m) }
            }.pickerStyle(.segmented).labelsHidden()
            HStack(alignment:.top,spacing:10) {
                Circle().fill(model.centered ? Color.green : (model.failed ? Color.orange : Color.secondary)).frame(width:8,height:8).padding(.top,5)
                Text(model.text).fixedSize(horizontal:false,vertical:true).frame(maxWidth:.infinity,alignment:.leading)
            }
            if model.mode != .off {
                if model.mode == .music {
                    Toggle("Рядом есть индикатор трансляции экрана",isOn:$model.av)
                    Text("Расчёт учитывает ширину обычного плеера и положение отступа. Таймеры и группы активностей могут иметь другую ширину.")
                        .foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                } else if model.mode == .size {
                    HStack(spacing:8) {
                        Text("Отступ, пт")
                        TextField("Ширина",text:$model.gapEntry).frame(width:74).onSubmit{model.applyWidth()}
                        Button("−0,5"){model.applyWidth(-0.5)}
                        Button("+0,5"){model.applyWidth(0.5)}
                        Button("Применить"){model.applyWidth()}
                    }
                    Text("Вручную меняется ширина свободного места в строке меню. Если сдвинутся другие значки, выберите «Как в macOS».")
                        .foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                } else {
                    if !model.trusted {
                        Button("Разрешить доступ к MenuBarAgent",action:model.promptAccess).buttonStyle(.borderedProminent)
                        Text("В разделе «Обход защиты системы и приложений» выберите только MenuBarAgent.").font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                    } else {
                        Button("Проверить заново",action:model.reset)
                    }
                }
                if !model.coordinates.isEmpty {
                    Text(model.coordinates).monospacedDigit().foregroundStyle(.secondary).font(.system(size:12)).fixedSize(horizontal:false,vertical:true)
                }
                if model.mode != .music { DisclosureGroup("Измерения",isExpanded:$model.measuring) {
                    Text(model.debugText.isEmpty ? "Координаты Apple недоступны" : model.debugText)
                        .font(.system(size:11,design:.monospaced)).frame(maxWidth:.infinity,alignment:.leading).fixedSize(horizontal:false,vertical:true)
                }.font(.caption).foregroundStyle(.secondary) }
            }

            Divider()
            Toggle("Лимиты Codex только при открытом плеере",isOn:$model.quotas).toggleStyle(.switch)
            if model.quotas {
                HStack {
                    Text(model.error ?? (model.reading ? "Запрашиваю данные…" : "Откройте системный плеер, чтобы увидеть лимиты и время сброса.")).font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                    Spacer()
                    Button(action:model.loadQuota){Image(systemName:"arrow.clockwise")}.disabled(model.reading).help("Обновить")
                }
                Text(model.popupStatus).font(.system(size:12)).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                Text(model.inputDiagnostic).font(.system(size:12)).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                HStack {
                    Button(model.choosingMusic ? "Выберите капсулу" : "Выбрать музыкальную капсулу",action:model.beginChoosingMusic)
                    Spacer()
                    Toggle("Показ по нажатию",isOn:$model.estimatedFallback).toggleStyle(.switch)
                }.font(.caption)
                if model.estimatedFallback {
                    HStack {
                        Text("Отступ сверху, пт")
                        Slider(value:$model.fallbackOffset,in:170...360,step:2)
                        Text("\(Int(model.fallbackOffset))").monospacedDigit()
                    }.font(.caption).foregroundStyle(.secondary)
                }
                if let snapshot = model.snapshot, !model.expired {
                    Text(snapshot.windows.map { $0.windowName + "  " + String($0.remaining) + "%" }.joined(separator:"    ·    ")).font(.callout.monospacedDigit())
                }
            }
            Spacer(minLength:0)
            HStack {
                Button("Убрать отступ и выйти"){NSApp.terminate(nil)}
                Spacer()
                Button("Свернуть"){ NSApp.keyWindow?.orderOut(nil) }.keyboardShortcut(.defaultAction)
            }
        }.padding(24).frame(maxWidth:.infinity,alignment:.topLeading)
        }.frame(minWidth:445,minHeight:500)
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
            if CommandLine.arguments.contains("--popup-fixture-ci") {self.startReady([]);return}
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
        let w = NSWindow(contentRect:.init(x:0,y:0,width:468,height:680),styleMask:[.titled,.closable,.miniaturizable,.resizable,.fullSizeContentView],backing:.buffered,defer:false)
        w.title = "Island Center"
        w.titleVisibility = .hidden
        w.isReleasedWhenClosed = false
        w.titlebarAppearsTransparent = true
        w.contentView = NSHostingView(rootView:Setup(model:model,launchSummary:launchSummary).padding(.top,22))
        w.setContentSize(NSSize(width:468,height:680))
        w.minSize = NSSize(width:445,height:520)
        w.center()
        window = w
        model.displaySettings = { [weak self] in self?.show() }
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
