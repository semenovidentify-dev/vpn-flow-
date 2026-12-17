#!/usr/bin/env python3
"""338 verifies the native 521 fixes. Keep local redaction and security tests."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
# Both end() implementations already include close-before-notify in core 3c1e17bc.
for name, expected in [('olc/olc-mtslink/src/session.rs', '    /// `signalEnded`: the session is over for good; said once.\n    fn end(&self, reason: &str) {\n        // Closed first: whoever reads `Ended` finds the session closed.\n        let first = !self.ended.swap(true, Ordering::AcqRel);\n        self.closed.store(true, Ordering::Release);\n        self.stopped.send_replace(true);\n        // Go leaves the last generation to `Close`; nothing can use it\n        // once the session is closed, so it goes now.\n        self.teardown(None);\n        if first {\n            let _ = self.news.try_send(EngineEvent::Ended(reason.to_owned()));\n        }\n    }\n'), ('olc/olc-dion/src/session.rs', '    /// `signalEnded`: the session is over for good; said once.\n    pub(crate) fn end(&self, reason: &str) {\n        // Closed first: whoever reads `Ended` finds the session closed.\n        let first = !self.ended.swap(true, Ordering::AcqRel);\n        self.closed.store(true, Ordering::Release);\n        self.stopped.send_replace(true);\n        if let Some(gen) = locked(&self.gen).take() {\n            gen.stop_sync();\n        }\n        if first {\n            let _ = self.news.try_send(EngineEvent::Ended(reason.to_owned()));\n        }\n    }\n')]:
    if (root / name).read_text().count(expected) != 1:
        raise SystemExit("Missing upstream close-before-notify in " + name)
if "provider_base: cfg.checked_provider_base()?.map(str::to_owned)" not in (root / "olc/olc-client/src/carrier.rs").read_text():
    raise SystemExit("Missing upstream provider validation")
pending = {}
for name, old, new in [
    ('olc/olc-client/src/config.rs', '            .field("provider_base", &self.provider_base)', '            .field("provider_base", &hidden(&self.provider_base))'),
    ('olc/olc-client/src/carrier.rs', '            .field("provider_base", &self.provider_base)', '            .field("provider_base", &self.provider_base.as_deref().map(hidden))'),
    ('olc/olc-client/src/config.rs', '  assert!(matches!(\n            Config::from_json(br#"{"url":"u","key":"k","sock":"x"}"#),\n            Err(ConfigError::Parse(_))\n        ));\n    }\n}\n', '  assert!(matches!(\n            Config::from_json(br#"{"url":"u","key":"k","sock":"x"}"#),\n            Err(ConfigError::Parse(_))\n        ));\n    }\n}\n\n#[cfg(test)]\nmod pixel3553_provider_security_tests {\n    use super::*;\n    #[test]\n    fn pixel3553_provider_base_is_loopback_only() {\n        for base in ["http://127.0.0.1:9", "https://[::1]:443", "http://localhost"] {\n            assert!(is_loopback_http_base(base));\n        }\n        for base in ["https://example.com", "http://127.0.0.1@example.com", "file:///tmp/x", "http://192.0.2.1"] {\n            assert!(!is_loopback_http_base(base));\n            let mut cfg = Config::from_json(br#"{"url":"https://sfu.example/x","key":"k"}"#).unwrap();\n            cfg.provider_base = base.to_owned();\n            assert!(matches!(crate::carrier::CarrierJoin::from_config(&cfg, "mtslink"), Err(ConfigError::ProviderBase)));\n            assert!(!format!("{cfg:?}").contains(base));\n        }\n    }\n}\n'),
]:
    p = root / name
    s = pending.get(p, p.read_text())
    if s.count(old) != 1:
        raise SystemExit("Unexpected upstream backport anchor: " + name + " " + old[:80])
    pending[p] = s.replace(old, new, 1)
for p, s in pending.items():
    p.write_text(s)
print("VPNFLOW_UPSTREAM_3553_SOURCE PASS")
