import AppKit
import CoreAudio
import SwiftUI
import Foundation

// Only enumerate and select the system default OUTPUT. No taps, capture,
// microphone, per-application audio interception, or automatic changes.
struct AudioOutputDevice:Identifiable,Equatable,Sendable {
    let id:AudioDeviceID
    let uid:String
    let name:String
}
enum AudioOutputHAL {
    private static let system=AudioObjectID(kAudioObjectSystemObject)
    private static func address(_ selector:AudioObjectPropertySelector,scope:AudioObjectPropertyScope=kAudioObjectPropertyScopeGlobal)->AudioObjectPropertyAddress {
        AudioObjectPropertyAddress(mSelector:selector,mScope:scope,mElement:kAudioObjectPropertyElementMain)
    }
    private static func scalar<T>(_ object:AudioObjectID,_ selector:AudioObjectPropertySelector,scope:AudioObjectPropertyScope=kAudioObjectPropertyScopeGlobal,initial:T)->T? {
        var property=address(selector,scope:scope),value=initial,bytes=UInt32(MemoryLayout<T>.size)
        let result=withUnsafeMutablePointer(to:&value){AudioObjectGetPropertyData(object,&property,0,nil,&bytes,$0)}
        return result==noErr && Int(bytes)==MemoryLayout<T>.size ? value:nil
    }
    private static func string(_ object:AudioObjectID,_ selector:AudioObjectPropertySelector)->String? {
        var property=address(selector)
        var value:Unmanaged<CFString>?
        var bytes=UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
        guard AudioObjectGetPropertyData(object,&property,0,nil,&bytes,&value)==noErr,let value else{return nil}
        let result=(value.takeRetainedValue() as String).trimmingCharacters(in:.whitespacesAndNewlines)
        return !result.isEmpty && result.count<=512 ? result:nil
    }
    private static func hasOutput(_ id:AudioDeviceID)->Bool {
        var property=address(kAudioDevicePropertyStreamConfiguration,scope:kAudioDevicePropertyScopeOutput)
        var bytes:UInt32=0
        guard AudioObjectGetPropertyDataSize(id,&property,0,nil,&bytes)==noErr,
              Int(bytes)>=MemoryLayout<AudioBufferList>.size,bytes<=65536 else{return false}
        let storage=UnsafeMutableRawPointer.allocate(byteCount:Int(bytes),alignment:MemoryLayout<AudioBufferList>.alignment)
        defer{storage.deallocate()}
        guard AudioObjectGetPropertyData(id,&property,0,nil,&bytes,storage)==noErr else{return false}
        let list=storage.assumingMemoryBound(to:AudioBufferList.self)
        let count=Int(list.pointee.mNumberBuffers)
        guard count>0,count<=128,MemoryLayout<AudioBufferList>.size+(count-1)*MemoryLayout<AudioBuffer>.stride<=Int(bytes) else{return false}
        return UnsafeMutableAudioBufferListPointer(list).contains{$0.mNumberChannels>0}
    }
    static func devices()->[AudioOutputDevice] {
        var property=address(kAudioHardwarePropertyDevices),bytes:UInt32=0
        guard AudioObjectGetPropertyDataSize(system,&property,0,nil,&bytes)==noErr,
              bytes>0,bytes<=4096,Int(bytes)%MemoryLayout<AudioDeviceID>.stride==0 else{return []}
        var ids=[AudioDeviceID](repeating:0,count:Int(bytes)/MemoryLayout<AudioDeviceID>.stride)
        let result=ids.withUnsafeMutableBytes{data in AudioObjectGetPropertyData(system,&property,0,nil,&bytes,data.baseAddress!)}
        guard result==noErr else{return []}
        let count=min(ids.count,Int(bytes)/MemoryLayout<AudioDeviceID>.stride)
        return ids.prefix(count).compactMap{id in
            guard id != kAudioObjectUnknown,
                  scalar(id,kAudioDevicePropertyDeviceIsAlive,initial:UInt32(0))==1,
                  scalar(id,kAudioDevicePropertyDeviceCanBeDefaultDevice,scope:kAudioDevicePropertyScopeOutput,initial:UInt32(0))==1,
                  hasOutput(id),let name=string(id,kAudioObjectPropertyName),let uid=string(id,kAudioDevicePropertyDeviceUID) else{return nil}
            if scalar(id,kAudioDevicePropertyIsHidden,initial:UInt32(0))==1{return nil}
            return AudioOutputDevice(id:id,uid:uid,name:name)
        }.sorted{lhs,rhs in lhs.name.localizedStandardCompare(rhs.name) == .orderedAscending}
    }
    static func current()->AudioDeviceID? {
        guard let id=scalar(system,kAudioHardwarePropertyDefaultOutputDevice,initial:AudioDeviceID(kAudioObjectUnknown)),id != kAudioObjectUnknown else{return nil}
        return id
    }
    // Called only for explicit selection in the native menu. Revalidate UID in
    // case a device disconnected or the HAL reused an object ID. Listen for
    // the asynchronous HAL property update and verify exact readback.
    static func choose(_ selected:AudioOutputDevice)->String? {
        guard devices().contains(where:{$0.id==selected.id && $0.uid==selected.uid}) else{return "Устройство отключено"}
        if current()==selected.id{return nil}
        var property=address(kAudioHardwarePropertyDefaultOutputDevice)
        var settable=DarwinBoolean(false)
        guard AudioObjectIsPropertySettable(system,&property,&settable)==noErr,settable.boolValue else{return "Системный выход недоступен"}
        let signal=DispatchSemaphore(value:0),queue=DispatchQueue(label:"IslandFlow.output.ack",qos:.utility)
        let listener:AudioObjectPropertyListenerBlock={_,_ in if current()==selected.id{signal.signal()}}
        let listening=AudioObjectAddPropertyListenerBlock(system,&property,queue,listener)==noErr
        defer{if listening{AudioObjectRemovePropertyListenerBlock(system,&property,queue,listener)}}
        var id=selected.id
        guard AudioObjectSetPropertyData(system,&property,0,nil,UInt32(MemoryLayout<AudioDeviceID>.size),&id)==noErr else{return "Не удалось переключить выход"}
        if current()==selected.id{return nil}
        if listening {_ = signal.wait(timeout:.now()+1.5)} else {Thread.sleep(forTimeInterval:0.25)}
        return current()==selected.id ? nil:"Переключение не подтверждено"
    }
    static func selfTest(){
        let list=devices()
        precondition(Set(list.map(\.id)).count==list.count)
        precondition(list.allSatisfy{!$0.name.isEmpty && !$0.uid.isEmpty})
        precondition(choose(AudioOutputDevice(id:kAudioObjectUnknown,uid:"synthetic-invalid",name:"test")) != nil)
        if let id=current(),let device=list.first(where:{$0.id==id}){precondition(choose(device)==nil)}
        print("PASS CoreAudio default output list, invalid device rejection and current-output no-op (no route changed)")
    }
}
final class AudioDeviceItem:NSObject {
    let device:AudioOutputDevice
    init(_ device:AudioOutputDevice){self.device=device}
}
