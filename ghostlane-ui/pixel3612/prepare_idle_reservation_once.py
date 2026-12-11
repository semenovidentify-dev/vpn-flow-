#!/usr/bin/env python3
"""318 candidate: avoid duplicated idle reservation eligibility work after 315.
No timer changes. Apply to disposable source; not selected in current CI.
"""
from pathlib import Path
import sys
if sys.flags.optimize:
    raise SystemExit("3612 requires assertions")
root = Path(sys.argv[1]) / "olc/olc-vp8channel/src"
pending = {}
assert "mod pixel3592_empty_sample_tests" in (root / "channel.rs").read_text()
assert "fn idle_reservation(&self) -> (u32, bool)" in (root / "channel.rs").read_text()
for name, old, new in [
  [
    "channel.rs",
    "    fn idle_lab_quiet(&self, now: Instant) -> bool {",
    "    fn idle_lab_quiet_after_writer(&self, now: Instant) -> bool {"
  ],
  [
    "channel.rs",
    "            && [&self.data, &self.control].into_iter().all(|plane| {\n                plane.rt.as_ref().is_some_and(|rt| {\n                    !rt.sess.kcp().needs_timed_flush() && rt.sess.peek_output().is_none()\n                })\n            })\n            && self.writer.quiet_for_idle(&self.data, &self.control,\n                self.datagram.is_empty(), self.keyframe_wanted)\n    }",
    "            && [&self.data, &self.control].into_iter().all(|plane| {\n                plane.rt.as_ref().is_some_and(|rt| {\n                    !rt.sess.kcp().needs_timed_flush() && rt.sess.peek_output().is_none()\n                })\n            })\n    }\n\n    fn idle_lab_quiet(&self, now: Instant) -> bool {\n        self.idle_lab_quiet_after_writer(now)\n            && self.writer.quiet_for_idle(&self.data, &self.control,\n                self.datagram.is_empty(), self.keyframe_wanted)\n    }"
  ],
  [
    "channel.rs",
    "        let relaxed = self.relaxed_idle_allowed();\n        let skipped = self.writer.idle_skip_ticks(&self.data, &self.control,\n            self.datagram.is_empty(), self.keyframe_wanted, relaxed);\n        (skipped, relaxed && skipped != 0)",
    "        // All reads occur under the same channel lock. If the writer has\n        // work, no skip is possible regardless of idle lab qualification.\n        if !self.writer.quiet_for_idle(&self.data, &self.control,\n            self.datagram.is_empty(), self.keyframe_wanted) {\n            return (0, false);\n        }\n        let relaxed = self.idle_quiet_since.is_some_and(|since| {\n            let now = tokio::time::Instant::now().into_std();\n            now.saturating_duration_since(since) >= Duration::from_secs(5)\n                && self.idle_lab_quiet_after_writer(now)\n        });\n        let skipped = self.writer.idle_skip_ticks_known_quiet(relaxed);\n        (skipped, relaxed && skipped != 0)"
  ],
  [
    "writer.rs",
    "        if !self.quiet_for_idle(data, control, datagram_empty, keyframe_wanted) {\n            return 0;\n        }\n        let due = (self.idle_keepalive_every(relaxed) - self.idle_ticks)",
    "        if !self.quiet_for_idle(data, control, datagram_empty, keyframe_wanted) {\n            return 0;\n        }\n        self.idle_skip_ticks_known_quiet(relaxed)\n    }\n\n    // Only call after quiet_for_idle succeeded on the same writer state.\n    pub(crate) fn idle_skip_ticks_known_quiet(&self, relaxed: bool) -> u32 {\n        let due = (self.idle_keepalive_every(relaxed) - self.idle_ticks)"
  ]
]:
    p = root / name
    s = pending[p] if p in pending else p.read_text()
    assert s.count(old) == 1, (name, old[:100])
    pending[p] = s.replace(old, new, 1)
# CI 165: these reference helpers are now test-only. Keep -D warnings.
# Scope only the helpers, not their production replacement or the tests.
for name, signature in [
    ("channel.rs", "    pub(crate) fn relaxed_idle_allowed(&self) -> bool {"),
    ("writer.rs", "    pub(crate) fn idle_skip_ticks(&self, data: &Plane, control: &Plane,"),
]:
    path = root / name
    source = pending[path]
    assert source.count(signature) == 1, (name, signature)
    pending[path] = source.replace(signature, "    #[cfg(test)]\n" + signature, 1)
p = root / "channel.rs"
assert "mod pixel3612_idle_reservation_tests" not in pending[p]
pending[p] += "\n#[cfg(test)]\nmod pixel3612_idle_reservation_tests {\n    use super::*;\n\n    fn reference(c: &Channel) -> (u32, bool) {\n        if c.closed || !c.peer_confirmed || c.link_unhealthy {\n            return (0, false);\n        }\n        let relaxed = c.relaxed_idle_allowed();\n        let skipped = c.writer.idle_skip_ticks(&c.data, &c.control,\n            c.datagram.is_empty(), c.keyframe_wanted, relaxed);\n        (skipped, relaxed && skipped != 0)\n    }\n\n    #[tokio::test(start_paused = true)]\n    async fn pixel3612_reservation_matches_reference_across_lifecycle_and_work() {\n        for carrier in [Carrier::Vp8, Carrier::Vp9] {\n            let at = tokio::time::Instant::now().into_std();\n            let cfg = Config {\n                channel_id: \"reservation-equivalence\".into(),\n                room_url: \"local\".into(),\n                options: Options::with_defaults(30, 64),\n                constrained: true, carrier,\n            };\n            let mut c = Channel::with_epoch(&cfg, at, 7);\n            c.connect(at);\n            assert_eq!(c.idle_reservation(), reference(&c));\n            c.confirm_peer(&format_peer_id(9), at).unwrap();\n            for enabled in [false, true] {\n                c.set_idle_lab_enabled(enabled);\n                for i in 0..220 {\n                    tokio::time::advance(Duration::from_millis(33)).await;\n                    let now = tokio::time::Instant::now().into_std();\n                    let token = c.token();\n                    c.handle_incoming_frame(&epoch_header(token, 9, 7), now);\n                    c.tick(now, &mut |_| true);\n                    assert_eq!(c.idle_reservation(), reference(&c), \"tick {i}\");\n                    let saved = c.keyframe_wanted;\n                    c.keyframe_wanted = true;\n                    assert_eq!(c.idle_reservation(), (0, false));\n                    assert_eq!(c.idle_reservation(), reference(&c));\n                    c.keyframe_wanted = saved;\n                    let old = c.idle_quiet_since;\n                    c.idle_quiet_since = Some(now - Duration::from_secs(6));\n                    assert_eq!(c.idle_reservation(), reference(&c));\n                    c.idle_quiet_since = old;\n                }\n            }\n            c.notify_link_health(true);\n            assert_eq!(c.idle_reservation(), reference(&c));\n            c.close(tokio::time::Instant::now().into_std());\n            assert_eq!(c.idle_reservation(), reference(&c));\n        }\n    }\n}\n"
for p, s in pending.items():
    p.write_text(s)
print("OBHODUS_318_IDLE_RESERVATION_SOURCE PASS")
