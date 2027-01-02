import AppKit
import Combine
import UserNotifications
import UniformTypeIdentifiers
import ApplicationServices

enum EventKind:String,CaseIterable {
    case test, banner, mount, launch, quit, music
    var title:String {
        switch self {
        case .test: return "Тест карточки"
        case .banner: return "Видимые уведомления macOS"
        case .mount: return "Подключение внешнего диска"
        case .launch: return "Запуск выбранных приложений"
        case .quit: return "Выход из выбранных приложений"
        case .music: return "Смена трека"
        }
    }
    var priority:Int {
        switch self {case .test,.banner:return 3;case .mount:return 2;case .launch,.quit:return 1;case .music:return 0}
    }
}
struct IslandEvent:Identifiable {
    let id=UUID()
    let time=Date()
    let kind:EventKind
    let title:String
    let detail:String
    var bundle:String?=nil
    var senderAvatarData:Data?=nil
    var senderAvatar:NSImage? {senderAvatarData.flatMap(CoverArt.image)}
    var key:String { [kind.rawValue,bundle ?? "",title,detail].joined(separator:"\u{1f}") }
    var applicationName:String? {
        guard let bundle,let url=NSWorkspace.shared.urlForApplication(withBundleIdentifier:bundle),
              let app=Bundle(url:url),app.bundleIdentifier==bundle else{return nil}
        return (app.localizedInfoDictionary?["CFBundleDisplayName"] as? String) ??
               (app.localizedInfoDictionary?["CFBundleName"] as? String) ??
               (app.object(forInfoDictionaryKey:"CFBundleDisplayName") as? String) ??
               (app.object(forInfoDictionaryKey:"CFBundleName") as? String)
    }
    var icon:NSImage? {
        if kind == .test {return NSApplication.shared.applicationIconImage}
        guard let bundle,let url=NSWorkspace.shared.urlForApplication(withBundleIdentifier:bundle),Bundle(url:url)?.bundleIdentifier==bundle else{return nil}
        return NSWorkspace.shared.icon(forFile:url.path)
    }
}
protocol IslandEventSource:AnyObject {
    func connect(_ receive:@escaping (IslandEvent)->Void)
    func disconnect()
}
// Workspace only reports lifecycle. Never inspect a window title, notification store or log.
final class LifecycleSource:IslandEventSource {
    private var tokens=[NSObjectProtocol]()
    let apps:[String:String]
    let kinds:Set<EventKind>
    init(apps:[String:String],kinds:Set<EventKind>){self.apps=apps;self.kinds=kinds}
    func connect(_ receive:@escaping (IslandEvent)->Void){
        disconnect()
        let center=NSWorkspace.shared.notificationCenter
        if !apps.isEmpty {
            for (note,kind) in [(NSWorkspace.didLaunchApplicationNotification,EventKind.launch),(NSWorkspace.didTerminateApplicationNotification,EventKind.quit)] where kinds.contains(kind) {
                tokens.append(center.addObserver(forName:note,object:nil,queue:.main){[weak self] notification in
                    guard let self,let app=notification.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication,
                          let id=app.bundleIdentifier,let name=self.apps[id] else{return}
                    receive(IslandEvent(kind:kind,title:name,detail:kind == .launch ? "Приложение запущено" : "Работа завершена",bundle:id))
                })
            }
        }
        if kinds.contains(.mount) {
            tokens.append(center.addObserver(forName:NSWorkspace.didMountNotification,object:nil,queue:.main){note in
                guard let url=note.userInfo?[NSWorkspace.volumeURLUserInfoKey] as? URL,
                      let v=try? url.resourceValues(forKeys:[.volumeIsLocalKey,.volumeIsInternalKey,.volumeIsRemovableKey,.volumeIsBrowsableKey]),
                      v.volumeIsLocal==true, v.volumeIsBrowsable != false, v.volumeIsInternal==false, v.volumeIsRemovable==true else{return}
                receive(IslandEvent(kind:.mount,title:"Диск подключён",detail:"Новый том доступен в Finder",bundle:"com.apple.finder"))
            })
        }
    }
    func disconnect(){for token in tokens {NSWorkspace.shared.notificationCenter.removeObserver(token)};tokens.removeAll()}
    deinit {disconnect()}
}
struct EventQueue {
    private(set) var waiting=[IslandEvent]()
    private var recent=[String:Date]()
    mutating func insert(_ e:IslandEvent,now:Date=Date())->Bool {
        recent=recent.filter{now.timeIntervalSince($0.value)<4}
        guard recent[e.key]==nil else{return false}
        recent[e.key]=now
        if recent.count>40,let first=recent.min(by:{$0.value<$1.value}){recent[first.key]=nil}
        waiting.removeAll{now.timeIntervalSince($0.time)>120 || ($0.kind == .music && e.kind == .music)}
        let i=waiting.firstIndex{$0.kind.priority<e.kind.priority} ?? waiting.endIndex
        waiting.insert(e,at:i)
        if waiting.count>6 {waiting.removeLast()}
        return true
    }
    mutating func remove(_ id:UUID){waiting.removeAll{$0.id==id}}
    mutating func removeBanners(bundle:String?=nil){
        waiting.removeAll{$0.kind == .banner && (bundle==nil || $0.bundle==bundle)}
    }
    mutating func pop()->IslandEvent? {
        waiting.removeAll{Date().timeIntervalSince($0.time)>120}
        return waiting.isEmpty ? nil : waiting.removeFirst()
    }
    mutating func putBack(_ e:IslandEvent){
        let i=waiting.firstIndex{$0.kind.priority<=e.kind.priority} ?? waiting.endIndex
        waiting.insert(e,at:i);if waiting.count>6 {waiting.removeLast()}
    }
}
// Session-only feed. It deliberately does not represent the Notification
// Center history or clear another app's notification. Nothing is serialized.
struct ObservedBannerFeed {
    static let limit=20
    static let lifetime:TimeInterval=2*60*60
    private(set) var items=[IslandEvent]()
    mutating func prune(now:Date=Date()){
        items.removeAll{now.timeIntervalSince($0.time)>Self.lifetime}
    }
    mutating func insert(_ event:IslandEvent,now:Date=Date()){
        prune(now:now)
        guard event.kind == .banner,!items.contains(where:{$0.id==event.id}) else{return}
        items.insert(event,at:0)
        if items.count>Self.limit{items.removeLast(items.count-Self.limit)}
    }
    mutating func remove(_ id:UUID){items.removeAll{$0.id==id}}
    mutating func remove(bundle:String){items.removeAll{$0.bundle==bundle}}
    mutating func clear(){items.removeAll()}
    static func selfTest(){
        var f=ObservedBannerFeed()
        let test=IslandEvent(kind:.test,title:"fixture",detail:"not a real banner")
        f.insert(test);precondition(f.items.isEmpty)
        let example=IslandEvent(kind:.banner,title:"fixture",detail:"synthetic",bundle:"test.example")
        f.insert(example);f.insert(example);precondition(f.items.count==1)
        for n in 0...25{f.insert(IslandEvent(kind:.banner,title:String(n),detail:"synthetic",bundle:n%2==0 ? "test.example":nil))}
        precondition(f.items.count==limit)
        f.remove(bundle:"test.example");precondition(f.items.allSatisfy{$0.bundle != "test.example"})
        if let id=f.items.first?.id{f.remove(id);precondition(!f.items.contains{$0.id==id})}
        f.clear();precondition(f.items.isEmpty)
        f.insert(example);f.prune(now:Date().addingTimeInterval(lifetime+1));precondition(f.items.isEmpty)
        print("PASS bounded, ephemeral observed notification feed, identity grouping and local-only dismissal")
    }
}
struct NotificationFeedGroup:Identifiable {
    let id:String
    let bundle:String?
    var entries:[IslandEvent]
    var applicationName:String? {
        guard let bundle,let url=NSWorkspace.shared.urlForApplication(withBundleIdentifier:bundle),
              let b=Bundle(url:url),b.bundleIdentifier==bundle else{return nil}
        return (b.localizedInfoDictionary?["CFBundleDisplayName"] as? String) ??
               (b.localizedInfoDictionary?["CFBundleName"] as? String) ??
               (b.object(forInfoDictionaryKey:"CFBundleDisplayName") as? String) ??
               (b.object(forInfoDictionaryKey:"CFBundleName") as? String)
    }
}
final class IslandEvents:NSObject,ObservableObject {
    enum Mode:String,CaseIterable {
        case quiet,cards,system
        var title:String {
            switch self {case .quiet:return "Тихо · только в меню";case .cards:return "Карточки в островке";case .system:return "Через macOS · с учётом Фокуса"}
        }
    }
    @Published private(set) var current:IslandEvent?
    @Published private(set) var count=0
    @Published private(set) var detailed=false
    @Published private(set) var feedItems=[IslandEvent]()
    private var feed=ObservedBannerFeed()
    var onChange:(()->Void)?
    var onCount:((Int)->Void)?
    private let prefs=UserDefaults.standard
    private var mode:Mode {Mode(rawValue:prefs.string(forKey:"Events.mode") ?? "") ?? .quiet}
    private var apps:[String:String]{prefs.dictionary(forKey:"Events.apps") as? [String:String] ?? [:]}
    private func enabled(_ kind:EventKind)->Bool {
        guard kind != .music else{return false}
        return prefs.object(forKey:"Events."+kind.rawValue) as? Bool ?? [.test,.launch,.quit].contains(kind)
    }
    private var sources=[IslandEventSource]()
    private var queue=EventQueue()
    private var expiry:Timer?
    private var suspended=false
    private var busy=false
    private var manual=false
    func prepare(){
        prefs.removeObject(forKey:"Events.music")
        for s in sources{s.disconnect()};sources=[]
        if suspended{return}
        sources=[LifecycleSource(apps:apps,kinds:Set(EventKind.allCases.filter{enabled($0)}))]
        if enabled(.banner) && mode == .cards { sources.append(VisibleBannerSource()) }
        for s in sources {s.connect{[weak self] e in self?.post(e)}}
    }
    func setSuspended(_ value:Bool){
        guard suspended != value else{return}
        suspended=value;clear();prepare()
    }
    func setBusy(_ value:Bool){
        busy=value
        if !value {present()}
    }
    private func updateCount(){
        let n=queue.waiting.count+(current==nil ? 0 : 1)
        if count != n {count=n;onCount?(n)}
    }
    func clear(){
        expiry?.invalidate();expiry=nil;queue=EventQueue()
        feed.clear();publishFeed()
        current=nil;manual=false;detailed=false;updateCount();onChange?()
    }
    func post(_ e:IslandEvent){
        guard !suspended,enabled(e.kind),queue.insert(e) else{return}
        if e.kind == .banner && mode == .cards {feed.insert(e);publishFeed();onChange?()}
        if mode == .system {
            guard let msg=queue.pop(),msg.kind != .banner else{return}
            let content=UNMutableNotificationContent()
            content.title="Island Flow"
            content.body=msg.kind.title
            content.interruptionLevel = .active
            let request=UNNotificationRequest(identifier:msg.id.uuidString,content:content,trigger:nil)
            UNUserNotificationCenter.current().add(request){[weak self] error in
                if error != nil {DispatchQueue.main.async{self?.hold(msg)}}
            }
            return
        }
        if let old=current,!detailed,e.kind.priority>old.kind.priority {
            queue.putBack(old);current=nil
        }
        updateCount();present()
        if mode == .quiet {armExpiry(120)}
    }
    private func publishFeed(){
        if feedItems.map(\.id) != feed.items.map(\.id) {feedItems=feed.items}
    }
    func pruneFeed(){feed.prune();publishFeed()}
    var displayedFeed:[IslandEvent] {
        // Device/own test events are transient only; they are never retained
        // in the feed of observed external banners.
        if let current,current.kind != .banner{return [current]+feedItems}
        return feedItems
    }
    var feedGroups:[NotificationFeedGroup] {
        var groups=[NotificationFeedGroup]()
        for event in displayedFeed {
            let bundle=event.kind == .banner ? event.bundle:nil
            if let bundle,let i=groups.firstIndex(where:{$0.bundle==bundle}) {groups[i].entries.append(event)}
            else{groups.append(NotificationFeedGroup(id:bundle.map{"app:"+$0} ?? event.id.uuidString,bundle:bundle,entries:[event]))}
        }
        return groups
    }
    var feedHeight:CGFloat {
        guard !displayedFeed.isEmpty else{return 0}
        let rows=displayedFeed.count
        let groupHeaders=feedGroups.filter{$0.entries.count>1}.count
        return 34+min(252,CGFloat(rows*64+groupHeaders*24))+12
    }
    func dismissFeed(_ id:UUID){
        feed.remove(id);publishFeed();queue.remove(id)
        if current?.id==id {dismiss()} else {updateCount();onChange?()}
    }
    func dismissFeedGroup(_ bundle:String){
        feed.remove(bundle:bundle);publishFeed();queue.removeBanners(bundle:bundle)
        if current?.kind == .banner && current?.bundle==bundle {dismiss()} else{updateCount();onChange?()}
    }
    func clearFeed(){
        feed.clear();publishFeed();queue.removeBanners()
        if current?.kind == .banner {dismiss()} else{updateCount();onChange?()}
    }
    func seedFeedFixtureForHostedCI(){
        guard ProcessInfo.processInfo.environment["GITHUB_ACTIONS"]=="true",
              ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted",
              CommandLine.arguments.contains("--feed-fixture-ci") else{return}
        // Dedicated visual test fixture, never a production data source and
        // never presented as proof of real AX delivery.
        feed.clear()
        for event in [
            IslandEvent(kind:.banner,title:"Synthetic A",detail:"Hosted CI visual test"),
            IslandEvent(kind:.banner,title:"Synthetic B",detail:"Hosted CI visual test",bundle:"com.apple.Safari"),
            IslandEvent(kind:.banner,title:"Synthetic group message 1",detail:"Hosted CI visual test",bundle:"com.apple.finder"),
            IslandEvent(kind:.banner,title:"Synthetic group message 2",detail:"Hosted CI visual test",bundle:"com.apple.finder")
        ] {feed.insert(event)}
        publishFeed()
    }
    private func hold(_ e:IslandEvent){
        guard !suspended else{return};queue.putBack(e);updateCount();armExpiry(120)
    }
    private func present(){
        guard current==nil,!suspended,!busy,mode == .cards || manual else{return}
        current=queue.pop();updateCount()
        if current == nil {manual=false;return}
        detailed=false;armExpiry(5);onChange?()
    }
    private func armExpiry(_ seconds:Double){
        expiry?.invalidate()
        let t=Timer(timeInterval:seconds,repeats:false){[weak self] _ in
            guard let self else{return}
            if self.current == nil {self.clear()} else {self.dismiss()}
        }
        expiry=t;RunLoop.main.add(t,forMode:.common)
    }
    func dismiss(){
        expiry?.invalidate();expiry=nil
        current=nil;detailed=false
        present();updateCount()
        if current==nil {manual=false;onChange?()}
    }
    func expand(){
        guard current != nil else{return}
        detailed.toggle();armExpiry(detailed ? 15 : 5);onChange?()
    }
    @objc func show(){
        guard !suspended else{return}
        manual=true;present()
        if current != nil {detailed=true;armExpiry(15);onChange?()}
    }
    func openSource(){
        guard let e=current,let id=e.bundle,e.kind != .quit,
              let app=NSRunningApplication.runningApplications(withBundleIdentifier:id).first else{return}
        app.activate(options:[]);dismiss()
    }
    func makeMenu()->NSMenu {
        let menu=NSMenu()
        func add(_ name:String,_ selector:Selector,_ value:String?=nil,_ checked:Bool=false){
            let item=NSMenuItem(title:name,action:selector,keyEquivalent:"")
            item.target=self;item.representedObject=value;item.state=checked ? .on : .off;menu.addItem(item)
        }
        if count>0 {add("Показать события (\(count))",#selector(show));menu.addItem(.separator())}
        for m in Mode.allCases {add(m.title,#selector(changeMode(_:)),m.rawValue,m==mode)}
        menu.addItem(.separator())
        add("Тест карточки",#selector(testCard))
        add("Видимые уведомления macOS (эксперимент)",#selector(toggleBanners),nil,enabled(.banner) && mode == .cards)
        if enabled(.banner) {add("Проверить значок уведомления…",#selector(bannerDiagnostic))}
        if enabled(.banner) && !AXIsProcessTrusted() { add("Разрешение универсального доступа…",#selector(openAccessibility)) }
        for k in EventKind.allCases where k != .test && k != .banner && k != .music {add(k.title,#selector(toggle(_:)),k.rawValue,enabled(k))}
        menu.addItem(.separator())
        add("Добавить приложение…",#selector(choose))
        for (id,name) in apps.sorted(by:{$0.value<$1.value}){add("Убрать «\(name)»",#selector(remove(_:)),id)}
        return menu
    }
    @objc private func testCard(){
        guard !suspended else{return}
        manual=true
        let e=IslandEvent(kind:.test,title:"Island Flow",detail:"Тестовая карточка")
        if queue.insert(e) {updateCount();present()}
    }
    @objc private func bannerDiagnostic(){
        let alert=NSAlert();alert.messageText="Источник значка уведомления"
        alert.informativeText=VisibleBannerSource.identityDiagnostic()
        alert.addButton(withTitle:"OK");alert.runModal()
    }
    @objc private func openAccessibility(){
        if let url=URL(string:"x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"){NSWorkspace.shared.open(url)}
    }
    @objc private func toggleBanners(){
        if enabled(.banner) {
            prefs.set(false,forKey:"Events.banner");clear();prepare();return
        }
        let alert=NSAlert()
        alert.messageText="Показывать видимые уведомления?"
        alert.informativeText="Отдельное экспериментальное подключение: Island Flow читает только видимые баннеры процесса «Центр уведомлений» через универсальный доступ. Не открывает Центр уведомлений, не читает историю и не сохраняет тексты; не отправляет их в сеть. macOS может не предоставить текст или скрыть уведомление при Фокусе. macOS выдаёт более широкое разрешение, чем нужно Island Flow; его можно отозвать. Баннеры останутся также на штатном месте."
        alert.addButton(withTitle:"Включить и проверить разрешение");alert.addButton(withTitle:"Отмена")
        guard alert.runModal() == .alertFirstButtonReturn else{return}
        prefs.set(true,forKey:"Events.banner");prefs.set(Mode.cards.rawValue,forKey:"Events.mode");clear();prepare()
        let key=kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String
        if !AXIsProcessTrustedWithOptions([key:true] as CFDictionary) {openAccessibility()}
    }
    @objc private func changeMode(_ item:NSMenuItem){
        guard let v=item.representedObject as? String,let next=Mode(rawValue:v),next != mode else{return}
        if next == .cards {
            let alert=NSAlert()
            alert.messageText="Показывать карточки в островке?"
            alert.informativeText="Карточки исчезают через 5 секунд. Приложение не может надёжно узнать состояние Фокуса. Для автоматической тишины выбери «Через macOS». Карточки можно отключить в меню событий."
            alert.addButton(withTitle:"Включить карточки");alert.addButton(withTitle:"Отмена")
            guard alert.runModal() == .alertFirstButtonReturn else{return}
        }
        if next == .system {
            UNUserNotificationCenter.current().requestAuthorization(options:[.alert,.sound]){[weak self] ok,_ in
                DispatchQueue.main.async{
                    guard let self else{return}
                    if ok {self.prefs.set(v,forKey:"Events.mode");self.clear();self.prepare()}
                    else {let a=NSAlert();a.messageText="Нет разрешения на уведомления";a.informativeText="Проверь «Системные настройки» → «Уведомления» → Island Flow. Текущий режим сохранён.";a.runModal()}
                }
            }
        } else {prefs.set(v,forKey:"Events.mode");clear();prepare()}
    }
    @objc private func toggle(_ item:NSMenuItem){
        guard let raw=item.representedObject as? String,let k=EventKind(rawValue:raw) else{return}
        prefs.set(!enabled(k),forKey:"Events."+raw);clear();prepare()
    }
    @objc private func choose(){
        let panel=NSOpenPanel();panel.allowedContentTypes=[.applicationBundle];panel.directoryURL=URL(fileURLWithPath:"/Applications")
        panel.allowsMultipleSelection=false;panel.message="Сообщать о запуске и завершении выбранного приложения. Содержимое окон и уведомлений не читается."
        guard panel.runModal() == .OK,let url=panel.url,let id=Bundle(url:url)?.bundleIdentifier,id != Bundle.main.bundleIdentifier else{return}
        var list=apps;list[id]=url.deletingPathExtension().lastPathComponent
        prefs.set(list,forKey:"Events.apps");prepare()
    }
    @objc private func remove(_ item:NSMenuItem){
        guard let id=item.representedObject as? String else{return};var list=apps;list[id]=nil
        prefs.set(list,forKey:"Events.apps");clear();prepare()
    }
    deinit{expiry?.invalidate();for s in sources{s.disconnect()}}
}
