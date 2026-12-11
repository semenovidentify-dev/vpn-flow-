import AppKit
import WebKit
import Foundation

// Only the operator's randomly generated synthetic test marker is observed.
// No session export, extraction of message histories or automated messaging.
final class App: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
    let selfTest: Bool
    let report: URL?
    var window: NSWindow!
    var web: WKWebView!
    var status: NSTextField!
    var markerLabel: NSTextField!
    var startButton: NSButton!
    var copyButton: NSButton!
    var timer: Timer?
    var deadline: TimeInterval = 0
    var marker = ""
    var checking = false
    var started: TimeInterval = 0
    var armedURL: URL?
    var testFinished = false
    init(selfTest: Bool, report: URL?) { self.selfTest = selfTest; self.report = report }
    func applicationDidFinishLaunching(_ notification: Notification) {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = selfTest ? .nonPersistent() : .default()
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        web = WKWebView(frame: .zero, configuration: config)
        web.navigationDelegate = self
        web.uiDelegate = self
        if selfTest {
            marker = "SFTEST-" + String(repeating: "a", count: 24)
            window = NSWindow(contentRect: NSRect(x:0,y:0,width:400,height:300),
                styleMask:[.titled,.closable],backing:.buffered,defer:false)
            window.contentView = web
            window.orderFront(nil)
            web.loadHTMLString("<html><body><main id='column-center'><div>SFTEST-" + String(repeating: "b", count: 24) + "</div><div style='display:none'>" + marker + "</div></main></body></html>", baseURL:nil)
            DispatchQueue.main.asyncAfter(deadline:.now()+20) { [weak self] in self?.finishTest(false) }
            return
        }
        let heading = NSTextField(labelWithString: "Sales Flow · Web Test")
        heading.font = .systemFont(ofSize: 22, weight: .semibold)
        let instructions = NSTextField(wrappingLabelWithString: "Войдите в официальный Telegram Web, откройте «Избранное» и нажмите «Начать тест». Скопируйте тестовую строку и отправьте её в «Избранное» со своего телефона. Другие каналы не используются.")
        instructions.maximumNumberOfLines = 4
        status = NSTextField(wrappingLabelWithString: "Открываем Telegram Web…")
        status.textColor = .secondaryLabelColor
        markerLabel = NSTextField(labelWithString: "")
        markerLabel.isSelectable = true
        markerLabel.font = .monospacedSystemFont(ofSize: 13, weight: .medium)
        startButton = NSButton(title:"Начать тест",target:self,action:#selector(start))
        startButton.bezelStyle = .rounded
        copyButton = NSButton(title:"Скопировать строку",target:self,action:#selector(copyMarker))
        copyButton.isEnabled = false
        let reload = NSButton(title:"Открыть Telegram Web",target:self,action:#selector(openTelegram))
        let buttons = NSStackView(views:[startButton, copyButton, reload])
        buttons.orientation = .horizontal
        buttons.spacing = 12
        let top = NSStackView(views:[heading,instructions,buttons,markerLabel,status])
        top.orientation = .vertical
        top.alignment = .leading
        top.spacing = 8
        top.edgeInsets = NSEdgeInsets(top:16,left:20,bottom:16,right:20)
        let root = NSView()
        top.translatesAutoresizingMaskIntoConstraints = false
        web.translatesAutoresizingMaskIntoConstraints = false
        root.addSubview(top);root.addSubview(web)
        NSLayoutConstraint.activate([
            top.leadingAnchor.constraint(equalTo:root.leadingAnchor),
            top.trailingAnchor.constraint(equalTo:root.trailingAnchor),
            top.topAnchor.constraint(equalTo:root.topAnchor),
            instructions.widthAnchor.constraint(lessThanOrEqualTo:top.widthAnchor,constant:-40),
            status.widthAnchor.constraint(lessThanOrEqualTo:top.widthAnchor,constant:-40),
            web.topAnchor.constraint(equalTo:top.bottomAnchor),
            web.leadingAnchor.constraint(equalTo:root.leadingAnchor),
            web.trailingAnchor.constraint(equalTo:root.trailingAnchor),
            web.bottomAnchor.constraint(equalTo:root.bottomAnchor)
        ])
        window = NSWindow(contentRect:NSRect(x:0,y:0,width:1120,height:800),
            styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
        window.title="Sales Flow Web Test"
        window.minSize=NSSize(width:750,height:550)
        window.contentView=root
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        openTelegram()
    }
    func official(_ url: URL?) -> Bool { ProbeCore.official(url) }
    @objc func openTelegram() {
        timer?.invalidate();timer=nil;armedURL=nil
        marker="";markerLabel.stringValue="";copyButton.isEnabled=false
        startButton.isEnabled=true
        status.stringValue="Открываем официальный Telegram Web…"
        web.load(URLRequest(url:URL(string:"https://web.telegram.org/k/")!))
    }
    @objc func start() {
        guard official(web.url) else { status.stringValue="Сначала откройте официальный Telegram Web."; return }
        let alert=NSAlert()
        alert.messageText="Тест в «Избранном»"
        alert.informativeText="Подтвердите, что открыт ваш собственный чат «Избранное» или созданный вами тестовый канал."
        alert.addButton(withTitle:"Начать")
        alert.addButton(withTitle:"Отмена")
        guard alert.runModal() == .alertFirstButtonReturn else { return }
        marker=ProbeCore.newMarker()
        armedURL=web.url
        markerLabel.stringValue=marker
        copyButton.isEnabled=true
        startButton.isEnabled=false
        started=ProcessInfo.processInfo.systemUptime
        deadline=started+180
        status.stringValue="Ожидаем тестовую строку (до 3 минут)."
        timer?.invalidate()
        timer=Timer.scheduledTimer(withTimeInterval:0.5,repeats:true){[weak self] _ in self?.poll()}
        poll()
    }
    @objc func copyMarker() {
        guard !marker.isEmpty else { return }
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(marker,forType:.string)
    }
    func queryMarker(_ completion:@escaping(Bool)->Void) {
        guard let js=ProbeCore.script(marker) else { completion(false);return }
        web.evaluateJavaScript(js){ value,error in completion(error == nil && (value as? Bool == true)) }
    }
    func poll() {
        guard !checking else { return }
        guard official(web.url), web.url==armedURL else { finish(false,"Страница изменилась. Откройте Telegram Web и повторите тест.");return }
        if ProcessInfo.processInfo.systemUptime > deadline { finish(false,"Строка не обнаружена. Возможна несовместимость Telegram Web и WebKit.");return }
        checking=true
        let current=marker
        queryMarker{[weak self] found in
            guard let self=self else{return}
            self.checking=false
            if found && self.marker==current && self.startButton.isEnabled==false && self.official(self.web.url) && self.web.url==self.armedURL && ProcessInfo.processInfo.systemUptime<=self.deadline {
                self.finish(true,"Тестовая строка обнаружена.")
            }
        }
    }
    func finish(_ found:Bool,_ message:String) {
        timer?.invalidate();timer=nil;armedURL=nil;startButton.isEnabled=true;copyButton.isEnabled=false
        let elapsed=ProcessInfo.processInfo.systemUptime-started
        status.stringValue=message
        let data=ProbeCore.report(observed:found,elapsed:elapsed)
        if let json=try? JSONSerialization.data(withJSONObject:data,options:[.prettyPrinted,.sortedKeys]) {
            let alert=NSAlert()
            alert.messageText=message
            alert.informativeText=String(data:json,encoding:.utf8) ?? ""
            alert.addButton(withTitle:"Скопировать отчёт")
            alert.addButton(withTitle:"Закрыть")
            if alert.runModal() == .alertFirstButtonReturn {
                NSPasteboard.general.clearContents()
                NSPasteboard.general.setString(String(data:json,encoding:.utf8) ?? "",forType:.string)
            }
        }
    }
    func webView(_ webView:WKWebView,didFinish navigation:WKNavigation!) {
        if selfTest {
            queryMarker { [weak self] hidden in
                guard let self=self else{return}
                if hidden {self.finishTest(false);return}
                self.web.evaluateJavaScript("document.querySelector('#column-center').insertAdjacentHTML('beforeend','<div>"+self.marker+"</div>')") { _,error in
                    if error != nil {self.finishTest(false);return}
                    self.queryMarker { found in self.finishTest(found) }
                }
            }
        } else { status.stringValue="Войдите вручную. Затем откройте «Избранное»." }
    }
    func webView(_ webView:WKWebView,didFailProvisionalNavigation navigation:WKNavigation!,withError error:Error) {
        if selfTest {finishTest(false)} else {status.stringValue="Не удалось загрузить Telegram Web. Проверьте сеть и нажмите «Открыть Telegram Web»."}
    }
    func webViewWebContentProcessDidTerminate(_ webView:WKWebView) {
        if selfTest {finishTest(false)} else {timer?.invalidate();startButton.isEnabled=true;status.stringValue="Процесс WebKit завершился. Откройте Telegram Web заново."}
    }
    func webView(_ webView:WKWebView,decidePolicyFor action:WKNavigationAction,decisionHandler:@escaping(WKNavigationActionPolicy)->Void) {
        if selfTest {decisionHandler(.allow);return}
        if action.targetFrame?.isMainFrame == false {decisionHandler(.allow);return}
        decisionHandler(official(action.request.url) ? .allow : .cancel)
    }
    func finishTest(_ ok:Bool) {
        guard selfTest && !testFinished else{return}
        testFinished=true
        if let url=report {try? Data((ok ? "PASS\n":"FAIL\n").utf8).write(to:url,options:.atomic)}
        exit(ok ? 0 : 1)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool {true}
}
let args=CommandLine.arguments
let test=args.count == 3 && args[1]=="--selftest"
let app=NSApplication.shared
app.setActivationPolicy(.regular)
let delegate=App(selfTest:test,report:test ? URL(fileURLWithPath:args[2]):nil)
app.delegate=delegate
app.run()
