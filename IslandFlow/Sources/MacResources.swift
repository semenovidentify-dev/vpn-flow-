import AppKit
import Darwin
import Foundation

// Only global aggregate counters, no per-process content or persistent logs.
enum MacResources {
    static func cpuTicks()->(UInt64,UInt64)? {
        let host=mach_host_self();defer{mach_port_deallocate(mach_task_self_,host)}
        var info=host_cpu_load_info_data_t()
        var count=mach_msg_type_number_t(MemoryLayout<host_cpu_load_info_data_t>.size/MemoryLayout<integer_t>.size)
        let result=withUnsafeMutablePointer(to:&info){ptr in ptr.withMemoryRebound(to:integer_t.self,capacity:Int(count)){host_statistics(host,HOST_CPU_LOAD_INFO,$0,&count)}}
        guard result==KERN_SUCCESS else{return nil}
        let (u,s,i,n)=info.cpu_ticks
        return (UInt64(u)+UInt64(s)+UInt64(n),UInt64(i))
    }
    static func utilization(_ previous:(UInt64,UInt64)?,_ current:(UInt64,UInt64)?)->Double? {
        guard let a=previous,let b=current,b.0>=a.0,b.1>=a.1 else{return nil}
        let busy=b.0-a.0,idle=b.1-a.1
        guard busy+idle>0 else{return nil}
        return 100*Double(busy)/Double(busy+idle)
    }
    static func memory()->(used:UInt64,total:UInt64)? {
        let host=mach_host_self();defer{mach_port_deallocate(mach_task_self_,host)}
        var stats=vm_statistics64_data_t()
        var count=mach_msg_type_number_t(MemoryLayout<vm_statistics64_data_t>.size/MemoryLayout<integer_t>.size)
        let result=withUnsafeMutablePointer(to:&stats){ptr in ptr.withMemoryRebound(to:integer_t.self,capacity:Int(count)){host_statistics64(host,HOST_VM_INFO64,$0,&count)}}
        guard result==KERN_SUCCESS else{return nil}
        var page:vm_size_t=0
        guard host_page_size(host,&page)==KERN_SUCCESS,page>0 else{return nil}
        // Approximate Activity Monitor memory used: internal anonymous memory,
        // wired and compressed, less purgeable pages; excludes file cache.
        let internalPages=UInt64(stats.internal_page_count),purgeable=UInt64(stats.purgeable_count)
        let total=ProcessInfo.processInfo.physicalMemory
        let used=min(total,((internalPages>purgeable ? internalPages-purgeable:0)+UInt64(stats.wire_count)+UInt64(stats.compressor_page_count))*UInt64(page))
        return (used,total)
    }
    static func selfTest(){
        precondition(utilization((0,0),(3,7))==30)
        precondition(utilization((10,20),(9,20))==nil)
        if let m=memory(){precondition(m.total>0 && m.used<=m.total)}
        if ProcessInfo.processInfo.environment["GITHUB_ACTIONS"]=="true",ProcessInfo.processInfo.environment["RUNNER_ENVIRONMENT"]=="github-hosted" {
            let start=cpuTicks();Thread.sleep(forTimeInterval:0.22)
            precondition(utilization(start,cpuTicks()) != nil && memory() != nil)
            print("PASS actual hosted aggregate Mach CPU/RAM counters; values not persisted")
        }
        print("PASS aggregate resource snapshot arithmetic; no persistent samples")
    }
}
final class ResourceInspector:NSWindowController,NSWindowDelegate {
    private let cpu=NSProgressIndicator(),memory=NSProgressIndicator()
    private let cpuText=NSTextField(labelWithString:"Процессор: —"),memoryText=NSTextField(labelWithString:"Память: —")
    private var timer:Timer?,previous:(UInt64,UInt64)?
    init(){
        let window=NSWindow(contentRect:NSRect(x:0,y:0,width:342,height:194),styleMask:[.titled,.closable],backing:.buffered,defer:false)
        window.title="Ресурсы Mac";window.isReleasedWhenClosed=false
        super.init(window:window)
        window.delegate=self
        let stack=NSStackView();stack.orientation = .vertical;stack.alignment = .leading;stack.spacing=9
        stack.edgeInsets=NSEdgeInsets(top:17,left:19,bottom:15,right:19)
        for bar in [cpu,memory]{bar.style = .bar;bar.isIndeterminate=false;bar.minValue=0;bar.maxValue=100;bar.controlSize = .regular;bar.widthAnchor.constraint(equalToConstant:300).isActive=true}
        cpuText.font = .systemFont(ofSize:13,weight:.medium);memoryText.font = .systemFont(ofSize:13,weight:.medium)
        let detail=NSTextField(labelWithString:"Память — оценка без файлового кэша.");detail.font = .systemFont(ofSize:11);detail.textColor = .secondaryLabelColor
        let activity=NSButton(title:"Открыть Мониторинг системы",target:self,action:#selector(openActivity))
        activity.bezelStyle = .rounded
        [cpuText,cpu,memoryText,memory,detail,activity].forEach{stack.addArrangedSubview($0)}
        let container=NSView();container.addSubview(stack);stack.translatesAutoresizingMaskIntoConstraints=false
        NSLayoutConstraint.activate([stack.leadingAnchor.constraint(equalTo:container.leadingAnchor),stack.trailingAnchor.constraint(equalTo:container.trailingAnchor),stack.topAnchor.constraint(equalTo:container.topAnchor),stack.bottomAnchor.constraint(lessThanOrEqualTo:container.bottomAnchor)])
        window.contentView=container
    }
    required init?(coder:NSCoder){fatalError("init(coder:)")}
    func show(){
        guard let window else{return}
        if !window.isVisible {window.center()}
        NSApp.activate(ignoringOtherApps:true);window.makeKeyAndOrderFront(nil)
        if timer==nil{
            previous=MacResources.cpuTicks();sample()
            let t=Timer(timeInterval:1,repeats:true){[weak self] _ in self?.sample()}
            t.tolerance=0.15;timer=t;RunLoop.main.add(t,forMode:.common)
        }
    }
    private func sample(){
        guard window?.isVisible==true,window?.isMiniaturized==false else{stop();return}
        let current=MacResources.cpuTicks()
        if let value=MacResources.utilization(previous,current){cpu.doubleValue=value;cpuText.stringValue="Процессор: "+String(format:"%.0f%%",value)}
        else{cpu.doubleValue=0;cpuText.stringValue="Процессор: —"}
        previous=current
        if let m=MacResources.memory(),m.total>0 {
            let gb=1_073_741_824.0
            memory.doubleValue=100*Double(m.used)/Double(m.total)
            memoryText.stringValue=String(format:"Память: %.1f из %.1f ГБ",Double(m.used)/gb,Double(m.total)/gb)
        }else{memory.doubleValue=0;memoryText.stringValue="Память: —"}
    }
    private func stop(){timer?.invalidate();timer=nil;previous=nil}
    func windowWillClose(_ notification:Notification){stop()}
    func windowDidMiniaturize(_ notification:Notification){stop()}
    func windowDidDeminiaturize(_ notification:Notification){show()}
    @objc private func openActivity(){
        if let url=NSWorkspace.shared.urlForApplication(withBundleIdentifier:"com.apple.ActivityMonitor"){
            NSWorkspace.shared.openApplication(at:url,configuration:NSWorkspace.OpenConfiguration(),completionHandler:nil)
        }
    }
    deinit{stop()}
}
