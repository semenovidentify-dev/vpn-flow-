#!/usr/bin/env python3
"""309: bounded real VP9 plane reads and unchanged-task waker reuse."""
from pathlib import Path
import sys
root = Path(sys.argv[1])
for name, old, new in [
    ("olc/olc-client/src/plane.rs", "impl AsyncRead for PlaneIo {", "fn register_plane_waker(slot: &mut Option<Waker>, cx: &Context<'_>) {\n    match slot {\n        Some(w) if w.will_wake(cx.waker()) => {}\n        _ => *slot = Some(cx.waker().clone()),\n    }\n}\n\nfn read_plane_prefix(rx: &mut Receiver, buf: &mut ReadBuf<'_>) -> usize {\n    let n = rx.buffered().min(buf.remaining());\n    if n == 0 { return 0; }\n    rx.read(buf.initialize_unfilled_to(n))\n}\n\nimpl AsyncRead for PlaneIo {"),
    ("olc/olc-client/src/plane.rs", "        let n = st.rx.read(buf.initialize_unfilled());", "        let n = read_plane_prefix(&mut st.rx, buf);"),
    ("olc/olc-client/src/plane.rs", "        st.read_waker = Some(cx.waker().clone());", "        register_plane_waker(&mut st.read_waker, cx);"),
    ("olc/olc-client/src/plane.rs", "/// The lanes one session runs on: one batched lane (datachannel), or a lane\n", "#[cfg(test)]\nmod pixel3538_tests {\n    use super::*;\n    use olc_wire::record::Role;\n\n    #[test]\n    fn pixel3538_plane_prefix_reads_only_available_bytes() {\n        use std::mem::MaybeUninit;\n        for kind in [RecordLane::Data, RecordLane::Control] {\n            let keys = Arc::new(KeySet::new(&[8; 32], Role::Client).unwrap());\n            let peer = Arc::new(KeySet::new(&[8; 32], Role::Server).unwrap());\n            let mut tx = Sender::new(keys, kind, 4096);\n            let mut rx = Receiver::new(peer, kind, 8192);\n            let mut expected = Vec::new();\n            for len in [1usize, 97, 4096, 233] {\n                let data = vec![len as u8; len];\n                expected.extend_from_slice(&data);\n                let mut record = tx.seal(&data).unwrap().to_vec();\n                assert_eq!(rx.push(&mut record), Push::Taken(len));\n            }\n            let mut actual = Vec::new();\n            for capacity in [0usize, 3, 500, 8192, 8192] {\n                let mut storage = vec![MaybeUninit::<u8>::uninit(); capacity];\n                let mut b = ReadBuf::uninit(&mut storage);\n                let available = rx.buffered();\n                let n = read_plane_prefix(&mut rx, &mut b);\n                assert_eq!(n, capacity.min(available));\n                assert_eq!(b.initialized().len(), n);\n                b.advance(n);\n                actual.extend_from_slice(b.filled());\n                assert_eq!(rx.buffered(), available - n);\n            }\n            assert_eq!(actual, expected);\n        }\n    }\n\n    #[test]\n    fn pixel3538_plane_waker_preserves_identity_and_replacement() {\n        use std::sync::atomic::{AtomicUsize, Ordering};\n        use std::task::Wake;\n        #[derive(Default)]\n        struct Counter(AtomicUsize);\n        impl Wake for Counter {\n            fn wake(self: Arc<Self>) {\n                self.0.fetch_add(1, Ordering::Relaxed);\n            }\n        }\n        let a = Arc::new(Counter::default());\n        let b = Arc::new(Counter::default());\n        let wa = Waker::from(a.clone());\n        let wb = Waker::from(b.clone());\n        let mut slot = None;\n        for _ in 0..128 {\n            register_plane_waker(&mut slot, &Context::from_waker(&wa));\n            assert_eq!(Arc::strong_count(&a), 3);\n            assert!(slot.as_ref().unwrap().will_wake(&wa));\n        }\n        register_plane_waker(&mut slot, &Context::from_waker(&wb));\n        assert_eq!(Arc::strong_count(&a), 2);\n        slot.take().unwrap().wake();\n        assert_eq!(a.0.load(Ordering::Relaxed), 0);\n        assert_eq!(b.0.load(Ordering::Relaxed), 1);\n    }\n}\n\n/// The lanes one session runs on: one batched lane (datachannel), or a lane\n"),
]:
    p = root / name
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit("Unexpected anchor: " + name + " " + old[:80])
    p.write_text(s.replace(old, new, 1))
p = root / "olc/olc-client/src/plane.rs"
s = p.read_text()
old = "st.write_waker = Some(cx.waker().clone());"
if s.count(old) != 2:
    raise SystemExit("Unexpected plane writer waker count")
p.write_text(s.replace(old, "register_plane_waker(&mut st.write_waker, cx);"))
