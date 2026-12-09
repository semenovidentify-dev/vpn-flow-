#!/usr/bin/env python3
"""Keep the outgoing ICE diagnostic path local to its only owner, drive."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-rtc/src/peer.rs"
s = p.read_text()
edits = [
  [
    "    /// The path media last went on ([`note_path`]), said once per change.\n    path: Mutex<Option<(&'static str, SocketAddr)>>,\n",
    ""
  ],
  [
    "            path: Mutex::new(None),\n",
    ""
  ],
  [
    "    events: &mut Vec<Event>,\n) -> Result<Instant, String> {\n    let mut rtc = lock(&sh.rtc);",
    "    events: &mut Vec<Event>,\n    path: &mut PathNote,\n) -> Result<Instant, String> {\n    let mut rtc = lock(&sh.rtc);"
  ],
  [
    "note_path(sh, \"tcp\", t.destination, &t.contents);",
    "note_path(sh, path, \"tcp\", t.destination, &t.contents);"
  ],
  [
    "note_path(sh, \"relay\", t.destination, &t.contents);",
    "note_path(sh, path, \"relay\", t.destination, &t.contents);"
  ],
  [
    "note_path(sh, \"direct udp\", t.destination, &t.contents);",
    "note_path(sh, path, \"direct udp\", t.destination, &t.contents);"
  ],
  [
    "    let mut events = Vec::new();\n    let mut lines = Vec::new();",
    "    let mut events = Vec::new();\n    let mut lines = Vec::new();\n    // Only this driver observes or reports its outgoing media path.\n    let mut path = PathNote::default();"
  ],
  [
    "        let wake = match pump(&sh, &sock, &mut relays, &mut conns, &mut events) {",
    "        let wake = match pump(&sh, &sock, &mut relays, &mut conns, &mut events, &mut path) {"
  ],
  [
    "stats.due(sh.name, path_kind(&sh), &local, now)",
    "stats.due(sh.name, path.kind(), &local, now)"
  ],
  [
    "lock(stats).ended(sh.name, path_kind(&sh), &local, Instant::now())",
    "lock(stats).ended(sh.name, path.kind(), &local, Instant::now())"
  ],
  [
    "/// The kind of path media went on last ([`note_path`]), or `none yet`.\nfn path_kind(sh: &Shared) -> &'static str {\n    lock(&sh.path).map_or(\"none yet\", |(kind, _)| kind)\n}\n",
    "/// Diagnostic state exclusively owned by drive, never used for routing.\n#[derive(Default)]\nstruct PathNote(Option<(&'static str, SocketAddr)>);\n\nimpl PathNote {\n    fn kind(&self) -> &'static str {\n        self.0.map_or(\"none yet\", |(kind, _)| kind)\n    }\n\n    // Some(false) = first path; Some(true) = moved; None = no change.\n    fn observe(&mut self, kind: &'static str, destination: SocketAddr, contents: &[u8]) -> Option<bool> {\n        if contents.first().is_none_or(|b| *b < 2) {\n            return None;\n        }\n        let next = (kind, destination);\n        if self.0 == Some(next) {\n            return None;\n        }\n        let moved = self.0.is_some();\n        self.0 = Some(next);\n        Some(moved)\n    }\n}\n"
  ],
  [
    "fn note_path(sh: &Shared, kind: &'static str, destination: SocketAddr, contents: &[u8]) {\n    if contents.first().is_none_or(|b| *b < 2) {\n        return;\n    }\n    let mut path = lock(&sh.path);\n    if path.is_some_and(|(k, d)| k == kind && d == destination) {\n        return;\n    }\n    let moved = path.is_some();\n    *path = Some((kind, destination));\n    drop(path);\n",
    "fn note_path(sh: &Shared, path: &mut PathNote, kind: &'static str, destination: SocketAddr, contents: &[u8]) {\n    let Some(moved) = path.observe(kind, destination, contents) else {\n        return;\n    };\n"
  ],
  [
    "    /// A relayed candidate ranks by its path to the TURN server, as\n",
    "    #[test]\n    fn pixel3511_driver_path_note_preserves_diagnostics() {\n        let a: SocketAddr = \"192.0.2.1:443\".parse().unwrap();\n        let b: SocketAddr = \"[2001:db8::1]:443\".parse().unwrap();\n        let mut path = PathNote::default();\n        assert_eq!(path.kind(), \"none yet\");\n        assert_eq!(path.observe(\"tcp\", a, &[]), None);\n        assert_eq!(path.observe(\"tcp\", a, &[0]), None);\n        assert_eq!(path.observe(\"tcp\", a, &[1, 0]), None);\n        assert_eq!(path.kind(), \"none yet\");\n        assert_eq!(path.observe(\"tcp\", a, &[22]), Some(false));\n        for _ in 0..4096 {\n            assert_eq!(path.observe(\"tcp\", a, &[128]), None);\n            assert_eq!(path.observe(\"relay\", b, &[1]), None);\n        }\n        assert_eq!(path.kind(), \"tcp\");\n        assert_eq!(path.observe(\"tcp\", b, &[128]), Some(true));\n        assert_eq!(path.observe(\"relay\", b, &[128]), Some(true));\n        assert_eq!(path.kind(), \"relay\");\n        assert_eq!(path.observe(\"direct udp\", a, &[128]), Some(true));\n        assert_eq!(path.kind(), \"direct udp\");\n        assert_eq!(path.observe(\"direct udp\", a, &[128]), None);\n        // A new driver/generation starts with no diagnostic path.\n        let mut next = PathNote::default();\n        assert_eq!(next.kind(), \"none yet\");\n        assert_eq!(next.observe(\"tcp\", a, &[128]), Some(false));\n    }\n\n    /// A relayed candidate ranks by its path to the TURN server, as\n"
  ]
]
for old, new in edits:
    if s.count(old) != 1:
        raise SystemExit("Unexpected peer path anchor: " + old[:100])
    s = s.replace(old, new, 1)
p.write_text(s)
