import AppKit

final class Overlay: NSPanel {
    init(level: NSWindow.Level) {
        super.init(contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        backgroundColor = .clear
        isOpaque = false
        hasShadow = false
        isReleasedWhenClosed = false
        isFloatingPanel = true
        self.level = level
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary, .ignoresCycle]
        hidesOnDeactivate = false
        animationBehavior = .none
        isMovable = false
    }
    override var canBecomeKey: Bool {false}
    override var canBecomeMain: Bool {false}
    func put(_ frame: CGRect) {
        if self.frame != frame { setFrame(frame, display: true) }
        if !isVisible {orderFrontRegardless()}
    }
}
