#!/usr/bin/env python3
"""318 optional short OLUB batch stack visitor; apply after 315 native overlays.
Mutually exclusive with 3518. Not wired into CI. Use disposable source only.
"""
from pathlib import Path
import sys
if sys.flags.optimize:
    raise SystemExit("3611 requires assertions")
root = Path(sys.argv[1]) / "olc/olc-vp8channel/src"
wire = root / "wire.rs"
channel = root / "channel.rs"
w, c = wire.read_text(), channel.read_text()
assert "mod pixel3592_empty_sample_tests" in c, "Apply after 315"
assert "validated_datagram_batch" not in w and "validated_datagram_batch" not in c, "3518 and 3611 are mutually exclusive"
assert "visit_datagram_batch_payload" not in w and "visit_datagram_batch_payload" not in c
assert "let mut packets = Vec::with_capacity(4);" in w
assert w.count("/// A datagram too large for one sample (`ErrTrafficPayloadTooLarge`).") == 1
old_import = "random_epoch, split_datagram_batch_payload, split_datagram_payload, split_kcp_payload,"
new_import = "random_epoch, visit_datagram_batch_payload, split_datagram_payload, split_kcp_payload,"
old = "            if let Some(packets) = split_datagram_batch_payload(payload) {\n                let mut n = 0;\n                for packet in packets {\n                    if let Some(d) = split_datagram_payload(packet) {\n                        if self.handle_datagram(h.src, d, now) {\n                            n += 1;\n                        }\n                    }\n                }\n                return Inbound::DatagramBatch(n);\n            }"
new = "            let mut n = 0;\n            if visit_datagram_batch_payload(payload, |packet| {\n                if let Some(d) = split_datagram_payload(packet) {\n                    if self.handle_datagram(h.src, d, now) {\n                        n += 1;\n                    }\n                }\n            }).is_some() {\n                return Inbound::DatagramBatch(n);\n            }"
assert c.count(old_import) == 1 and c.count(old) == 1
assert c.count("split_datagram_batch_payload") == 2
w = w.replace("/// A datagram too large for one sample (`ErrTrafficPayloadTooLarge`).", "/// Visit a fully validated OLUB batch. Short batches use four stack slots;\n/// longer batches retain the original parser, including whole-batch rejection.\n/// Never invoke the visitor until the entire batch has been validated.\npub(crate) fn visit_datagram_batch_payload<'a>(\n    payload: &'a [u8], mut visit: impl FnMut(&'a [u8]),\n) -> Option<()> {\n    let mut rest = payload.strip_prefix(&DATAGRAM_BATCH_MAGIC)?;\n    let mut packets: [&[u8]; 4] = [&[]; 4];\n    let mut count = 0;\n    while !rest.is_empty() {\n        if count == packets.len() {\n            // No callbacks have run. The old parser revalidates the full batch.\n            for packet in split_datagram_batch_payload(payload)? {\n                visit(packet);\n            }\n            return Some(());\n        }\n        if rest.len() < BATCH_LEN_LEN {\n            return None;\n        }\n        let size = usize::from(u16::from_be_bytes([rest[0], rest[1]]));\n        let body = &rest[BATCH_LEN_LEN..];\n        if size == 0 || size > body.len() {\n            return None;\n        }\n        let (packet, tail) = body.split_at(size);\n        packets[count] = packet;\n        count += 1;\n        rest = tail;\n    }\n    for &packet in &packets[..count] {\n        visit(packet);\n    }\n    Some(())\n}\n\n/// A datagram too large for one sample (`ErrTrafficPayloadTooLarge`).", 1)
w += "\n#[cfg(test)]\nmod pixel3611_batch_stack_tests {\n    use super::*;\n\n    fn compare(payload: &[u8]) {\n        let expected = split_datagram_batch_payload(payload);\n        let mut delivered = Vec::new();\n        let got = visit_datagram_batch_payload(payload, |packet| delivered.push(packet));\n        assert_eq!(got.is_some(), expected.is_some());\n        match expected {\n            Some(packets) => assert_eq!(delivered, packets),\n            None => assert!(delivered.is_empty(), \"invalid batch delivered a prefix\"),\n        }\n    }\n\n    #[test]\n    fn pixel3611_stack_and_fallback_match_full_batch_parser() {\n        compare(b\"not OLUB\");\n        let mut batch = DATAGRAM_BATCH_MAGIC.to_vec();\n        compare(&batch);\n        for n in 1..=64usize {\n            let packet = vec![n as u8; (n * 17) % 1200 + 1];\n            append_batch_packet(&mut batch, &packet);\n            compare(&batch);\n            for tail in [&[0u8][..], &[0, 0][..], &[0xff, 0xff, 1][..]] {\n                let mut bad = batch.clone();\n                bad.extend_from_slice(tail);\n                compare(&bad);\n            }\n        }\n        for end in 0..batch.len() {\n            compare(&batch[..end]);\n        }\n    }\n\n    #[test]\n    fn pixel3611_callback_order_and_non_udp_entries_preserved() {\n        for count in [0, 1, 4, 5, 12] {\n            let mut batch = DATAGRAM_BATCH_MAGIC.to_vec();\n            for n in 0..count {\n                let p: &[u8] = if n % 2 == 0 { b\"OLUDdata\" } else { b\"not UDP\" };\n                append_batch_packet(&mut batch, p);\n            }\n            let expected: Vec<_> = split_datagram_batch_payload(&batch).unwrap()\n                .into_iter().filter_map(split_datagram_payload).collect();\n            let mut got = Vec::new();\n            assert!(visit_datagram_batch_payload(&batch, |p| {\n                if let Some(d) = split_datagram_payload(p) { got.push(d); }\n            }).is_some());\n            assert_eq!(got, expected);\n        }\n    }\n}\n"
c = c.replace(old_import, new_import, 1).replace(old, new, 1)
assert "split_datagram_batch_payload" not in c
wire.write_text(w)
channel.write_text(c)
print("OBHODUS_318_SHORT_BATCH_SOURCE PASS")
