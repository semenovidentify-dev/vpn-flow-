import AppKit
import SwiftUI
import Darwin

struct Usage: View {
    @ObservedObject var model: Model
    let expanded: Bool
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
        Group {
            if expanded {
                VStack(spacing:11) {
                    HStack {
                        Text("Codex · остаток").font(.headline)
                        Spacer()
                        Button(action:model.loadQuota){Image(systemName:"arrow.clockwise")}.disabled(model.reading).help("Обновить лимиты")
                        Button { model.displaySettings?() } label:{Image(systemName:"gearshape")}.help("Настройки")
                        Button {model.detail = false} label:{ Image(systemName:"chevron.up") }.help("Свернуть")
                    }.buttonStyle(.plain)
                    if windows.isEmpty {
                        Text(model.error ?? (model.reading ? "Запрашиваю данные…" : "Лимиты пока недоступны")).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                    } else {
                        ForEach(windows.indices,id:\.self){ i in
                            let w = windows[i]
                            HStack(spacing:8) {
                                ring(w)
                                Text(w.windowName)
                                Text("\(w.remaining)%").fontWeight(.semibold).monospacedDigit()
                                Spacer()
                                Text(reset(w)).foregroundStyle(.secondary)
                            }.font(.system(size:12))
                        }
                    }
                    Spacer(minLength:0)
                    if let sample = model.sampled, !windows.isEmpty {
                        HStack(spacing:3) {
                            Text(model.error == nil ? "Остаток на" : "Последние данные на")
                            Text(sample,style:.time)
                            Spacer()
                            Text("Сброс по местному времени")
                        }.font(.system(size:10)).foregroundStyle(.secondary)
                    }
                }.padding(16).frame(width:294,height:152)
            } else {
                Button {model.detail = true} label: {
                    HStack(spacing:5) {
                        if windows.isEmpty {
                            Image(systemName:"gauge.with.dots.needle.50percent")
                            Text(model.reading ? "Обновляю…" : "Лимит недоступен")
                        } else {
                            ForEach(windows.indices,id:\.self) { i in
                                let w = windows[i]
                                if i > 0 {Capsule().fill(.white.opacity(0.22)).frame(width:1,height:12)}
                                ring(w)
                                Text(w.minutes == 10080 ? "7д" : w.windowName.replacingOccurrences(of:" ",with:"").replacingOccurrences(of:".",with:"")).foregroundStyle(.secondary)
                                Text("\(w.remaining)%").monospacedDigit().fontWeight(.semibold)
                            }
                        }
                    }.font(.system(size:11)).frame(width:166,height:26).contentShape(Capsule())
                }.buttonStyle(.plain).help("Остаток Codex. Нажмите, чтобы увидеть время сброса")
            }
        }
        .glassEffect(.regular.tint(.black.opacity(0.4)),in:RoundedRectangle(cornerRadius:expanded ? 24 : 13,style:.continuous))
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
    var body: some View {
        VStack(alignment:.leading,spacing:18) {
            HStack(spacing:12) {
                Image(systemName:"capsule.fill").font(.system(size:24))
                    .overlay(Image(systemName:"waveform").font(.system(size:11,weight:.bold)).foregroundStyle(Color(nsColor:.windowBackgroundColor)))
                Text("Island Center").font(.system(size:23,weight:.semibold))
            }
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
            Toggle("Лимиты Codex рядом с активностями",isOn:$model.quotas).toggleStyle(.switch)
            if model.quotas {
                HStack {
                    Text(model.error ?? (model.reading ? "Запрашиваю данные…" : "Нажмите на проценты, чтобы увидеть время сброса.")).font(.caption).foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                    Spacer()
                    Button(action:model.loadQuota){Image(systemName:"arrow.clockwise")}.disabled(model.reading).help("Обновить")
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
        }.padding(24).frame(width:468,height:542,alignment:.topLeading)
    }
}

@main @MainActor final class CenterApp: NSObject, NSApplicationDelegate {
    private let model = Model()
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
        let menu = NSMenu()
        let main = NSMenuItem()
        menu.addItem(main)
        let submenu = NSMenu()
        submenu.addItem(withTitle:"Настройки",action:#selector(show),keyEquivalent:",").target = self
        submenu.addItem(withTitle:"Завершить Island Center",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        main.submenu = submenu
        NSApp.mainMenu = menu
        let w = NSWindow(contentRect:.init(x:0,y:0,width:468,height:542),styleMask:[.titled,.closable,.miniaturizable,.fullSizeContentView],backing:.buffered,defer:false)
        w.title = "Island Center"
        w.titleVisibility = .hidden
        w.isReleasedWhenClosed = false
        w.titlebarAppearsTransparent = true
        w.contentView = NSHostingView(rootView:Setup(model:model).padding(.top,22))
        w.setContentSize(NSSize(width:468,height:564))
        w.center()
        window = w
        model.displaySettings = { [weak self] in self?.show() }
        model.start()
        show()
    }
    @objc func show() {
        window?.makeKeyAndOrderFront(nil)
        NSApp.activate()
    }
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool) -> Bool {show();return true}
    func applicationWillTerminate(_ notification: Notification) { model.cleanup() }
}
