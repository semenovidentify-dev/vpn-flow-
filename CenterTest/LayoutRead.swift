import AppKit
import ApplicationServices
import CoreGraphics
import Foundation

/// Read-only verification of the exact user-selected menu-bar layout preference.
/// No defaults writes, bookmarks, FDA request, root, debugger or injection.
enum LayoutRead {
    static var expected:URL {FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Group Containers/com.apple.MenuBar/Library/Preferences/com.apple.MenuBar.plist")}
    struct Summary {
        let ordinary:Int
        let live:[String]
        let nowPlayingModule:Bool
        let malformed:Bool
    }
    static func parse(_ data:Data) throws -> Summary {
        guard data.count <= 2_097_152,
              let root=try PropertyListSerialization.propertyList(from:data,options:[],format:nil) as? [String:Any],
              let table=root["TrailingItemPreferredPositions"] as? [String:Any] else{throw CocoaError(.fileReadCorruptFile)}
        var live=[String](),ordinary=0,module=false,malformed=false
        for (key,value) in table {
            guard let n=value as? NSNumber,CFGetTypeID(n) != CFBooleanGetTypeID(),n.doubleValue.isFinite else {malformed=true;continue}
            let lower=key.lowercased()
            if lower.contains("live-activity-pill-") { live.append("\(key): \(n.doubleValue)") }
            else if lower.hasPrefix("status:") || lower.hasPrefix("module:") {ordinary += 1}
            if lower=="module:nowplaying" || lower=="module:now-playing" {module=true}
        }
        return Summary(ordinary:ordinary,live:live.sorted(),nowPlayingModule:module,malformed:malformed)
    }
    static func readSelected(_ url:URL)->String {
        guard url.standardizedFileURL.resolvingSymlinksInPath()==expected.standardizedFileURL.resolvingSymlinksInPath()
        else{return "Выбран не тот файл. Читаем только com.apple.MenuBar.plist."}
        let scoped=url.startAccessingSecurityScopedResource()
        defer{if scoped{url.stopAccessingSecurityScopedResource()}}
        do {
            let resource=try url.resourceValues(forKeys:[.isRegularFileKey,.fileSizeKey])
            guard resource.isRegularFile==true,let count=resource.fileSize,count<=2_097_152 else{throw CocoaError(.fileReadCorruptFile)}
            let result=try parse(Data(contentsOf:url))
            return """
            Обычные status/module позиции: \(result.ordinary)
            Обычный module:NowPlaying: \(result.nowPlayingModule ? "есть" : "нет")
            Строки live-activity-pill: \(result.live.count)
            \(result.live.joined(separator:"\n"))
            Неожиданные значения: \(result.malformed ? "есть" : "нет")
            Наличие строки не доказывает, что система применяет её. Thaw сообщал об игнорировании веса и перетаскивания Live Activities. Ничего не изменено.
            """
        }catch{return "Не удалось прочитать выбранный файл или распознать таблицу. Никаких изменений."}
    }
    private static func attr(_ e:AXUIElement,_ k:String)->CFTypeRef? {var v:CFTypeRef?;return AXUIElementCopyAttributeValue(e,k as CFString,&v) == .success ? v:nil}
    private static func frame(_ e:AXUIElement)->CGRect? {
        guard let p=attr(e,"AXPosition"),let s=attr(e,"AXSize"),CFGetTypeID(p)==AXValueGetTypeID(),CFGetTypeID(s)==AXValueGetTypeID() else{return nil}
        var pt=CGPoint.zero,size=CGSize.zero
        guard AXValueGetValue(p as! AXValue,.cgPoint,&pt),AXValueGetValue(s as! AXValue,.cgSize,&size) else{return nil}
        return CGRect(origin:pt,size:size)
    }
    static func inspectVisiblePills()->String {
        guard AXIsProcessTrusted() else{return "Accessibility не разрешена. Проверка AX не выполнена."}
        guard let process=NSRunningApplication.runningApplications(withBundleIdentifier:"com.apple.MenuBarAgent").first else{return "MenuBarAgent не найден (проверка предназначена для macOS 27)."}
        let root=AXUIElementCreateApplication(process.processIdentifier)
        AXUIElementSetMessagingTimeout(root,0.2)
        guard let windows=attr(root,"AXWindows") as? [AXUIElement] else{return "AX не предоставил окна MenuBarAgent."}
        var lines=Set<String>()
        let display=CGDisplayBounds(CGMainDisplayID())
        for window in windows.prefix(12) {
            AXUIElementSetMessagingTimeout(window,0.2)
            guard let rect=frame(window),abs(rect.minX-display.minX)<=2,abs(rect.maxX-display.maxX)<=2,rect.height<=70,abs(rect.minY-display.minY)<=4,
                  let children=attr(window,"AXChildren") as? [AXUIElement] else{continue}
            for child in children.prefix(100) {
                AXUIElementSetMessagingTimeout(child,0.15)
                var owner:pid_t=0
                guard AXUIElementGetPid(child,&owner) == .success,owner==process.processIdentifier,
                      let identifier=attr(child,"AXIdentifier") as? String,identifier.hasPrefix("live-activity-pill-") else{continue}
                var settable=DarwinBoolean(false)
                let check=AXUIElementIsAttributeSettable(child,"AXPosition" as CFString,&settable)
                let r=frame(child).map{String(format:"x=%.0f y=%.0f w=%.0f h=%.0f",$0.minX,$0.minY,$0.width,$0.height)} ?? "нет доступной геометрии"
                lines.insert("\(identifier) · \(r) · AXPosition writable: \(check == .success && settable.boolValue ? "да" : "нет")")
            }
        }
        return lines.isEmpty ? "Не найдено видимых Live Activity pills в AX окна строки меню. Это не доказывает отсутствие активности." : lines.sorted().joined(separator:"\n")
    }
    static func selfTest() throws {
        let d=try PropertyListSerialization.data(fromPropertyList:["TrailingItemPreferredPositions":["status:com.example::Item-0":100.0,"module:NowPlaying":20.0,"live-activity-pill-test":30.0,"unrelated":true]],format:.binary,options:0)
        let s=try parse(d)
        precondition(s.ordinary==2 && s.nowPlayingModule && s.live.count==1 && s.malformed)
        print("PASS exact layout key parser; separates ordinary NowPlaying module and Live Activity candidates; read only")
    }
}
