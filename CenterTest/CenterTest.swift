import AppKit
import SwiftUI
import Foundation
import Darwin
import CryptoKit
import Security
import ApplicationServices
import UniformTypeIdentifiers

enum Compatibility {
    private static let testedBuild = "26C5035r"
    private static let testedHash = "62793cce3f3a2466e5d83e1e1bc69b215dbed45b1f2b346db79260a1dafa03cf"
    private static let testedUUIDs: Set<String> = ["DE472913A81D35BE9584EC597987E015","802DB0F6B9CF38378952C767D6C216B1"]
    static func build() -> String {
        var size = 0
        guard sysctlbyname("kern.osversion",nil,&size,nil,0) == 0, size > 1, size < 128 else { return "Неизвестен" }
        var bytes = [CChar](repeating:0,count:size)
        guard sysctlbyname("kern.osversion",&bytes,&size,nil,0) == 0 else { return "Неизвестен" }
        return String(cString:bytes)
    }
    private static func run(_ exe: String, _ args: [String]) -> String? {
        let p = Process(), pipe = Pipe()
        p.executableURL = URL(fileURLWithPath:exe)
        p.arguments = args; p.standardOutput = pipe; p.standardError = FileHandle.nullDevice
        do {
            try p.run()
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            p.waitUntilExit()
            guard p.terminationStatus == 0, data.count < 8192 else { return nil }
            return String(data:data,encoding:.utf8)
        } catch { return nil }
    }
    private static func sha(_ file: URL) -> String? {
        guard let h = try? FileHandle(forReadingFrom:file) else{return nil}
        defer { try? h.close() }
        var hasher=SHA256(),total=0
        do {
            while let data = try h.read(upToCount:1024*1024), !data.isEmpty {
                total += data.count; guard total <= 256*1024*1024 else { return nil }
                hasher.update(data:data)
            }
            return hasher.finalize().map { String(format:"%02x",$0) }.joined()
        } catch{return nil}
    }
    private static func verifyApple(_ app: URL) -> Bool {
        var code: SecStaticCode?, requirement: SecRequirement?
        let flags=SecCSFlags(rawValue:0)
        guard SecStaticCodeCreateWithPath(app as CFURL,flags,&code)==errSecSuccess,let code,
              SecRequirementCreateWithString("anchor apple" as CFString,flags,&requirement)==errSecSuccess,let requirement else{return false}
        return SecStaticCodeCheckValidity(code,flags,requirement)==errSecSuccess
    }
    private static func uuids(_ output: String) -> Set<String> {
        let pattern = #"UUID:\s*([0-9A-Fa-f-]{36})"#
        guard let regex=try? NSRegularExpression(pattern:pattern) else{return []}
        let ns=output as NSString
        return Set(regex.matches(in:output,range:NSRange(location:0,length:ns.length)).map {
            ns.substring(with:$0.range(at:1)).replacingOccurrences(of:"-",with:"").uppercased()
        })
    }
    static func check() -> String {
        let installed=build()
        let app=URL(fileURLWithPath:"/System/Library/CoreServices/MenuBarAgent.app",isDirectory:true)
        let bin=app.appendingPathComponent("Contents/MacOS/MenuBarAgent")
        let signed=verifyApple(app)
        let hash=sha(bin)
        let uuidValues=run("/usr/bin/dwarfdump",["--uuid",bin.path]).map(uuids) ?? []
        let uuidMatch = !uuidValues.isEmpty && uuidValues==testedUUIDs
        let matches=installed==testedBuild && hash==testedHash && uuidMatch && signed
        let sip=(run("/usr/bin/csrutil",["status"]) ?? "Не удалось проверить").trimmingCharacters(in:.whitespacesAndNewlines)
        let dynamicBuild = ["26C5035r","26C5047e"].contains(installed)
        return """
        Версия: \(ProcessInfo.processInfo.operatingSystemVersionString)
        Build: \(installed)
        MenuBarAgent: \(Bundle(url:app)?.object(forInfoDictionaryKey:"CFBundleVersion") as? String ?? "Неизвестен")
        Подпись Apple: \(signed ? "подтверждена" : "не подтверждена")
        SHA-256: \(hash ?? "Не удалось прочитать")
        UUID: \(uuidValues.sorted().joined(separator:", "))
        Точный beta manifest 26C5035r: \(matches ? "совпадает; это не подтверждает UX" : "НЕ совпадает")
        DynamicEnabler: \(dynamicBuild ? "build входит в опубликованные beta tests; Mac без выреза не проверялся" : "build не входит в опубликованные beta tests")
        \(sip)
        Вывод: подтверждённого способа включить штатный центральный Island на этом Mac нет. Даже совпадение бинарных идентификаторов не подтверждает работоспособность внешнего монитора. Эта проверка ничего не изменяет.
        """
    }
    static func selfTest() {
        let sample="UUID: DE472913-A81D-35BE-9584-EC597987E015 (arm64e) /test"
        precondition(uuids(sample)==["DE472913A81D35BE9584EC597987E015"])
        precondition(["26C5035r","26C5047e"].contains("26C91")==false)
        print("PASS read-only UUID normalization and build verdict fixtures")
    }
}

@MainActor final class SpacerModel: ObservableObject {
    @Published var width: Double=80 { didSet { update() } }
    @Published var active=false
    @Published var showHandle=true { didSet { update() } }
    @Published var report="Нажмите «Проверить совместимость»."
    @Published var checking=false
    @Published var layoutReport="Таблица не выбрана."
    private var item: NSStatusItem?
    private var visibility: NSKeyValueObservation?
    var actualWidth: CGFloat { item?.button?.frame.width ?? 0 }
    func enable() {
        guard item==nil else{return}
        let s=NSStatusBar.system.statusItem(withLength:CGFloat(width))
        s.behavior=[.removalAllowed]
        s.autosaveName="IslandCenterTestSpacer"
        item=s; active=true
        visibility=s.observe(\.isVisible,options:[.new]){[weak self] _,change in
            if change.newValue==false { Task { @MainActor in self?.remove() } }
        }
        update()
    }
    func update() {
        guard let item else{return}
        item.length=CGFloat(min(600,max(24,width)))
        item.button?.title=showHandle ? "↔" : ""
        item.button?.toolTip="Center Test: регулируемая ширина"
        item.button?.target=self; item.button?.action=#selector(showWindow)
    }
    @objc func showWindow() {
        NSApp.activate(ignoringOtherApps:true)
        NSApp.windows.first(where: { $0.canBecomeKey })?.makeKeyAndOrderFront(nil)
    }
    func remove() {
        visibility?.invalidate();visibility=nil
        if let item { NSStatusBar.system.removeStatusItem(item) }
        item=nil;active=false
    }
    func chooseLayout() {
        let panel=NSOpenPanel()
        panel.directoryURL=LayoutRead.expected.deletingLastPathComponent()
        panel.title="Выбрать только com.apple.MenuBar.plist"
        panel.message="Только чтение. Никаких записей, Full Disk Access или изменений."
        panel.allowedContentTypes=[.propertyList]
        panel.canChooseFiles=true;panel.canChooseDirectories=false;panel.allowsMultipleSelection=false
        panel.begin{[weak self] response in
            guard response == .OK,let url=panel.url else{return}
            Task { @MainActor in
                let result=await Task.detached(priority:.utility){LayoutRead.readSelected(url)}.value
                self?.layoutReport=result
            }
        }
    }
    func inspectPills() {
        guard AXIsProcessTrusted() else {
            let opts=[kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String:true] as CFDictionary
            _ = AXIsProcessTrustedWithOptions(opts)
            layoutReport="Если разрешите «Универсальный доступ», повторите проверку. Читаются только идентификаторы и рамки системных pills."
            return
        }
        Task {
            let result=await Task.detached(priority:.utility){LayoutRead.inspectVisiblePills()}.value
            layoutReport=result
        }
    }
    func check() {
        guard !checking else{return}
        checking=true
        Task {
            let value=await Task.detached(priority:.utility){Compatibility.check()}.value
            report=value;checking=false
        }
    }
    func fixture() async {
        let e=ProcessInfo.processInfo.environment
        guard CommandLine.arguments.contains("--spacer-fixture"),e["GITHUB_ACTIONS"]=="true",e["RUNNER_ENVIRONMENT"]=="github-hosted" else{return}
        width=80;enable()
        try? await Task.sleep(for:.milliseconds(500))
        let first = actualWidth
        width=240
        try? await Task.sleep(for:.milliseconds(500))
        let second = actualWidth
        print("SPACER measured actual width \(first) -> \(second)")
        precondition(first > 0 && second > first)
        remove();precondition(!active)
        print("PASS real NSStatusItem width changes and removal")
        exit(0)
    }
}
struct CenterView: View {
    @StateObject private var model=SpacerModel()
    var body: some View {
        ScrollView {
            VStack(alignment:.leading,spacing:18) {
                Text("Center Test").font(.largeTitle.weight(.semibold))
                Text("Безопасный эксперимент со строкой меню").font(.title2)
                Text("1. Запустите музыку, чтобы появился родной индикатор.\n2. Добавьте разделитель ↔.\n3. Удерживая ⌘, попробуйте перетащить ↔ правее индикатора.\n4. Увеличьте ширину, пока музыка не окажется ближе к центру.").font(.body).fixedSize(horizontal:false,vertical:true)
                HStack {
                    Button(model.active ? "Убрать разделитель" : "Добавить разделитель") { model.active ? model.remove() : model.enable() }.buttonStyle(.borderedProminent)
                    Button("Сбросить ширину") { model.width=80 }
                }.controlSize(.large)
                HStack {
                    Slider(value:$model.width,in:24...600,step:4)
                    Text("\(Int(model.width)) pt").monospacedDigit().frame(width:70)
                }.disabled(!model.active)
                Toggle("Показывать ручку ↔",isOn:$model.showHandle).disabled(!model.active)
                Text("Если другие значки исчезают или индикатор не перемещается, уменьшите ширину или уберите разделитель. Порядок системных Live Activities не гарантирован.").foregroundStyle(.secondary).fixedSize(horizontal:false,vertical:true)
                Divider()
                Button("Проверить совместимость") { model.check() }.disabled(model.checking).controlSize(.large)
                if model.checking { ProgressView().controlSize(.small) }
                Text(model.report).font(.body).textSelection(.enabled).fixedSize(horizontal:false,vertical:true)
                Divider()
                Text("Таблица позиций MenuBarAgent").font(.headline)
                Button("Выбрать com.apple.MenuBar.plist (только чтение)") {model.chooseLayout()}.controlSize(.large)
                Button("Проверить видимые Live Activities через Accessibility") {model.inspectPills()}.controlSize(.large)
                Text(model.layoutReport).font(.body).textSelection(.enabled).fixedSize(horizontal:false,vertical:true)
                Button("Убрать разделитель и выйти") { model.remove();NSApp.terminate(nil) }.controlSize(.large)
            }.padding(24).frame(maxWidth:.infinity,alignment:.leading)
        }.frame(minWidth:560,minHeight:510).task{await model.fixture()}
    }
}
@main struct CenterTestApp: App {
    init() {
        if CommandLine.arguments.contains("--self-test") { Compatibility.selfTest();try! LayoutRead.selfTest();exit(0) }
    }
    var body: some Scene {
        WindowGroup("Center Test"){CenterView()}.defaultSize(width:660,height:760)
    }
}
