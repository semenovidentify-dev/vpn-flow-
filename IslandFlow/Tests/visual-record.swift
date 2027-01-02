// Hosted CI only, a public ScreenCaptureKit stream of a cropped region of a
// clean synthetic desktop. No personal Mac, notification content or audio.
import Foundation
import ScreenCaptureKit
import CoreMedia
import CoreVideo
import AVFoundation
import CoreGraphics

final class CaptureWriter:NSObject,SCStreamOutput {
    private let writer:AVAssetWriter
    private let input:AVAssetWriterInput
    private let queue:DispatchQueue
    private var started=false,frames=0
    init(url:URL,width:Int,height:Int,queue:DispatchQueue)throws{
        self.queue=queue
        writer=try AVAssetWriter(outputURL:url,fileType:.mov)
        input=AVAssetWriterInput(mediaType:.video,outputSettings:[
            AVVideoCodecKey:AVVideoCodecType.h264,AVVideoWidthKey:width,AVVideoHeightKey:height,
            AVVideoCompressionPropertiesKey:[AVVideoAverageBitRateKey:4_000_000,AVVideoMaxKeyFrameIntervalKey:15]
        ])
        input.expectsMediaDataInRealTime=true
        guard writer.canAdd(input) else{throw NSError(domain:"capture",code:1)}
        writer.add(input)
        super.init()
    }
    func stream(_ stream:SCStream,didOutputSampleBuffer sampleBuffer:CMSampleBuffer,of outputType:SCStreamOutputType){
        guard outputType == .screen,CMSampleBufferIsValid(sampleBuffer),CMSampleBufferDataIsReady(sampleBuffer),
              CMSampleBufferGetImageBuffer(sampleBuffer) != nil else{return}
        if let attachments=CMSampleBufferGetSampleAttachmentsArray(sampleBuffer,createIfNecessary:false) as? [[SCStreamFrameInfo:Any]],
           let status=attachments.first?[.status] as? Int,status != SCFrameStatus.complete.rawValue {return}
        if !started{
            guard writer.startWriting() else{return}
            writer.startSession(atSourceTime:CMSampleBufferGetPresentationTimeStamp(sampleBuffer));started=true
        }
        if input.isReadyForMoreMediaData,input.append(sampleBuffer){frames+=1}
    }
    func finish()async throws{
        let count=queue.sync{frames}
        guard count>=5,started else{throw NSError(domain:"capture",code:2)}
        queue.sync{input.markAsFinished()}
        await withCheckedContinuation{(c:CheckedContinuation<Void,Never>) in writer.finishWriting{c.resume()}}
        guard writer.status == .completed else{throw writer.error ?? NSError(domain:"capture",code:3)}
        print("SCREEN_CAPTURE_COMPLETE frames=\(count)")
    }
}
@main struct HostedCapture {
    static func main()async throws{
        let env=ProcessInfo.processInfo.environment
        guard env["GITHUB_ACTIONS"]=="true",env["RUNNER_ENVIRONMENT"]=="github-hosted",CommandLine.arguments.count==7 else{return}
        let a=CommandLine.arguments
        guard let x=Double(a[2]),let y=Double(a[3]),let w=Int(a[4]),let h=Int(a[5]),let duration=Double(a[6]),
              w>0,h>0,w<=800,h<=600,duration>0,duration<=12 else{return}
        let output=URL(fileURLWithPath:a[1]),queue=DispatchQueue(label:"IslandFlow.ci.capture")
        let content=try await SCShareableContent.excludingDesktopWindows(false,onScreenWindowsOnly:true)
        guard let display=content.displays.first(where:{$0.displayID==CGMainDisplayID()}) else{throw NSError(domain:"capture",code:4)}
        let filter=SCContentFilter(display:display,excludingWindows:[])
        let cfg=SCStreamConfiguration()
        cfg.sourceRect=CGRect(x:x,y:y,width:Double(w),height:Double(h))
        cfg.width=w;cfg.height=h;cfg.minimumFrameInterval=CMTime(value:1,timescale:30)
        cfg.queueDepth=4;cfg.pixelFormat=kCVPixelFormatType_32BGRA;cfg.showsCursor=true
        let recorder=try CaptureWriter(url:output,width:w,height:h,queue:queue)
        let stream=SCStream(filter:filter,configuration:cfg,delegate:nil)
        try stream.addStreamOutput(recorder,type:.screen,sampleHandlerQueue:queue)
        try await stream.startCapture()
        print("SCREEN_CAPTURE_STARTED");fflush(stdout)
        try await Task.sleep(nanoseconds:UInt64(duration*1_000_000_000))
        try await stream.stopCapture()
        try await recorder.finish()
    }
}
