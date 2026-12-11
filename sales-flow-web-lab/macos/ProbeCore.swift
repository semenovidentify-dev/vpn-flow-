import Foundation

enum ProbeCore {
    static func official(_ url: URL?) -> Bool {
        guard let u = url, u.scheme == "https", u.host == "web.telegram.org",
              u.port == nil, u.user == nil, u.password == nil, u.query == nil,
              u.path == "/k/" || u.path == "/k" else { return false }
        return true
    }
    static func newMarker() -> String {
        "SFTEST-" + String(UUID().uuidString.replacingOccurrences(of:"-",with:"").lowercased().prefix(24))
    }
    static func validMarker(_ marker: String) -> Bool {
        marker.utf8.count == 31 && marker.range(of:"^SFTEST-[0-9a-f]{24}$",options:.regularExpression) != nil
    }
    static func script(_ marker: String) -> String? {
        guard validMarker(marker) else { return nil }
        return """
        (() => {
          const root = document.querySelector('#column-center');
          if (!root) return false;
          const marker = '\(marker)';
          const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
          let node;
          while ((node = walker.nextNode())) {
            if (node.nodeValue.trim() !== marker) continue;
            const el = node.parentElement;
            if (!el || el.closest('input, textarea, [contenteditable], [hidden], [aria-hidden="true"]')) continue;
            let visible = true;
            for (let parent = el; parent; parent = parent.parentElement) {
              const style = getComputedStyle(parent);
              if (style.display === 'none' || style.visibility !== 'visible' ||
                  Number(style.opacity) === 0) { visible = false; break; }
            }
            if (!visible) continue;
            const r = document.createRange(); r.selectNodeContents(node);
            const rect = r.getBoundingClientRect();
            if (rect.width > 0 && rect.height > 0 && rect.bottom > 0 &&
                rect.right > 0 && rect.top < innerHeight && rect.left < innerWidth) return true;
          }
          return false;
        })()
        """
    }
    static func report(observed: Bool, elapsed: Double) -> [String: Any] {
        ["test":"web_k_visible_marker","observed":observed,
         "elapsed_from_arm_seconds":elapsed.isFinite ? max(0,elapsed) : 0,
         "automatic_monitoring":false,"live_transport_verified":false]
    }
}
