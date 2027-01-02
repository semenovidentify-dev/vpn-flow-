import AppKit
import QuartzCore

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
        ignoresMouseEvents = true
    }
    override var canBecomeKey: Bool {false}
    override var canBecomeMain: Bool {false}
    func put(_ frame: CGRect) {
        if self.frame != frame { setFrame(frame, display: true) }
        if !isVisible {
            // Order in immediately. Animate only alpha, not frame or layout.
            alphaValue = NSWorkspace.shared.accessibilityDisplayShouldReduceMotion ? 1 : 0
            orderFrontRegardless()
            if alphaValue < 1 {
                NSAnimationContext.runAnimationGroup { context in
                    context.duration = 0.13
                    context.timingFunction = CAMediaTimingFunction(name:.easeOut)
                    animator().alphaValue = 1
                }
            }
        }
    }
    override func orderOut(_ sender: Any?) {
        // Close synchronously, with no deferred completion that can reopen.
        super.orderOut(sender)
        NSAnimationContext.runAnimationGroup { context in
            context.duration = 0
            animator().alphaValue = 1
        }
    }
}
