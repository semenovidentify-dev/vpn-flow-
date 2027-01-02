// Adapted from NotchKit/Sources/NotchKit/NotchContainer.swift
// Copyright (c) 2026 Duong Duc Trong — MIT, pinned revision
// 0d91ac0940f679bf306315fa5ba590e11e46cc3c.
// The original license is preserved in ThirdParty/NotchKit-LICENSE.txt.
// Island Flow adaptation: detached, top-anchored all-rounded native system
// glass, with an independent transparent compact row and existing pointer policy.
import AppKit
import SwiftUI
import Combine

final class SheetPresentation:ObservableObject {
    @Published private(set) var phase:NotchPhase = .collapsed
    @Published private(set) var animated=false
    let motion=NotchMotion.standard
    func set(_ next:NotchPhase,animated:Bool){
        if self.animated != animated{self.animated=animated}
        if phase != next{phase=next}
    }
}
private struct LegacyPopoverMaterial:NSViewRepresentable {
    func makeNSView(context:Context)->NSVisualEffectView{
        let view=NSVisualEffectView()
        view.material = .popover
        view.blendingMode = .behindWindow
        view.state = .active
        return view
    }
    func updateNSView(_ view:NSVisualEffectView,context:Context){}
}
// Core morphology from the audited MIT NotchContainer: one surface whose frame
// and shape animate together, fixed-size mounted content overflows it and is
// clipped/revealed. Incoming and outgoing content have separate scoped fades.
// No window frame or window alpha participates in this transition.
struct IslandMorphSurface<Expanded:View>:View {
    @ObservedObject var presentation:SheetPresentation
    @ViewBuilder let expanded:(CGSize)->Expanded
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency
    @Environment(\.accessibilityContrast) private var contrast
    @Namespace private var glassNamespace
    private var isOpen:Bool{presentation.phase == .expanded}
    private var motion:NotchMotion{presentation.motion}
    var body:some View {
        GeometryReader { proxy in
            let expandedSize=CGSize(width:max(1,proxy.size.width-4),height:max(1,proxy.size.height-4))
            let collapsedWidth=min(expandedSize.width,174)
            let collapsedHeight=min(expandedSize.height,26)
            // Four interpolating dimensions become one physical silhouette.
            let surfaceWidth=isOpen ? expandedSize.width:collapsedWidth
            let surfaceHeight=isOpen ? expandedSize.height:collapsedHeight
            let radius=isOpen ? min(26,expandedSize.height/2):collapsedHeight/2
            let shape=RoundedRectangle(cornerRadius:radius,style:.continuous)
            ZStack(alignment:.top) {
                Color.clear
                nativeSurface(
                    expandedContent(width:expandedSize.width,height:expandedSize.height)
                        .frame(width:surfaceWidth,height:surfaceHeight,alignment:.top)
                        .clipShape(shape),
                    shape:shape,radius:radius
                )
                .animation(presentation.animated ? motion.animation(for:presentation.phase):nil,value:presentation.phase)
            }
            .frame(maxWidth:.infinity,maxHeight:.infinity,alignment:.top)
        }
        .ignoresSafeArea()
    }
    private func expandedContent(width:CGFloat,height:CGFloat)->some View {
        expanded(CGSize(width:width,height:height))
            .frame(width:width,height:height,alignment:.top)
            .foregroundStyle(.primary)
            .opacity(isOpen ? 1:0)
            .allowsHitTesting(isOpen)
            .animation(presentation.animated ? motion.contentFade(isIncoming:isOpen):nil,value:isOpen)
    }
    @ViewBuilder private func nativeSurface<V:View>(_ content:V,shape:RoundedRectangle,radius:CGFloat)->some View {
        if reduceTransparency {
            content.background(Color(nsColor:.windowBackgroundColor),in:shape)
        } else {
            #if compiler(>=6.2)
            if #available(macOS 26,*) {
                GlassEffectContainer(spacing:0){
                    content
                        .glassEffect(contrast == .increased ? .regular:.clear,in:.rect(cornerRadius:radius))
                        .glassEffectID("IslandFlow.singleSheet",in:glassNamespace)
                        .glassEffectTransition(.materialize)
                }
            } else {
                content.background{LegacyPopoverMaterial().allowsHitTesting(false)}.clipShape(shape)
            }
            #else
            content.background{LegacyPopoverMaterial().allowsHitTesting(false)}.clipShape(shape)
            #endif
        }
    }
}
