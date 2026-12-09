#!/usr/bin/env python3
"""309 source-only: coalesce redundant below-threshold batch notifications."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-client/src/lane.rs"
s = p.read_text()
for old, new in [
    ("impl AsyncWrite for LaneIo {", "// Appending another below-threshold frame to an already nonempty,\n// non-due batch cannot change the flusher's deadline. A first frame,\n// due/full result, close and any transition away from an already-due\n// batch must keep the original notification behavior.\nfn queued_kick_needed(batch: &Batcher) -> bool {\n    batch.pending_len() == 0 || batch.due()\n}\n\nimpl AsyncWrite for LaneIo {"),
    ("        match st.batch.append(frame) {\n            Ok(Append::Queued) => {\n                drop(st);\n                lane.kick.notify_one();\n                Poll::Ready(Ok(frame.len()))\n            }", "        let kick_queued = queued_kick_needed(&st.batch);\n        match st.batch.append(frame) {\n            Ok(Append::Queued) => {\n                drop(st);\n                if kick_queued {\n                    lane.kick.notify_one();\n                }\n                Poll::Ready(Ok(frame.len()))\n            }"),
    ("    #[test]\n    fn the_datachannel_numbers() {", "    #[test]\n    fn pixel3536_queued_batch_keeps_deadline_and_required_kicks() {\n        let mut b = Batcher::new(&DATACHANNEL, DATACHANNEL.max_frame()).unwrap();\n        let now = Instant::now();\n        assert!(queued_kick_needed(&b));\n        assert_eq!(b.append(&[1; 8]).unwrap(), Append::Queued);\n        assert!(!queued_kick_needed(&b));\n        let turn = b.turn(Some(now), now);\n        for _ in 0..64 {\n            assert!(!queued_kick_needed(&b));\n            assert_eq!(b.append(&[2; 32]).unwrap(), Append::Queued);\n            assert_eq!(b.turn(Some(now), now), turn);\n        }\n        let limit = b.limit();\n        assert!(matches!(b.append(&vec![3; limit / 2]).unwrap(), Append::Due(_)));\n        assert!(queued_kick_needed(&b));\n        assert_eq!(b.turn(Some(now), now), Turn::Now);\n        assert_eq!(b.append(&vec![4; limit]).unwrap(), Append::Full);\n        assert!(queued_kick_needed(&b));\n        let batch = b.take().unwrap();\n        assert_eq!(batch.frames().len(), 8 + 64 * 32 + limit / 2);\n        b.done(batch);\n        assert!(queued_kick_needed(&b));\n        assert_eq!(b.append(&[5; 1]).unwrap(), Append::Queued);\n        assert!(!queued_kick_needed(&b));\n    }\n\n    #[test]\n    fn the_datachannel_numbers() {"),
]:
    if s.count(old) != 1:
        raise SystemExit("Unexpected 3536 anchor: " + old[:80])
    s = s.replace(old, new, 1)
p.write_text(s)
