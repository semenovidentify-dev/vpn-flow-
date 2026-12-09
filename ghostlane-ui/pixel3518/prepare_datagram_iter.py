#!/usr/bin/env python3
"""Validate complete datagram batches before allocation-free delivery."""
from pathlib import Path
import sys
root = Path(sys.argv[1]) / 'olc/olc-vp8channel/src'
for name, old, new in [
  [
    "wire.rs",
    "/// A datagram too large for one sample (`ErrTrafficPayloadTooLarge`).",
    "/// A fully validated OLUB batch, with no heap allocation for a list of\n/// borrowed packet slices. Validate the entire framing before yielding\n/// anything: unlike OLKB, a malformed suffix rejects every entry.\npub(crate) fn validated_datagram_batch(payload: &[u8]) -> Option<impl Iterator<Item = &[u8]> + '_> {\n    fn take_one<'a>(rest: &mut &'a [u8]) -> Option<&'a [u8]> {\n        if rest.len() < BATCH_LEN_LEN {\n            return None;\n        }\n        let size = usize::from(u16::from_be_bytes([rest[0], rest[1]]));\n        let body = &rest[BATCH_LEN_LEN..];\n        if size == 0 || size > body.len() {\n            return None;\n        }\n        let (packet, tail) = body.split_at(size);\n        *rest = tail;\n        Some(packet)\n    }\n\n    let start = payload.strip_prefix(&DATAGRAM_BATCH_MAGIC)?;\n    let mut check = start;\n    while !check.is_empty() {\n        take_one(&mut check)?;\n    }\n    let mut rest = start;\n    Some(std::iter::from_fn(move || take_one(&mut rest)))\n}\n\n/// A datagram too large for one sample (`ErrTrafficPayloadTooLarge`)."
  ],
  [
    "channel.rs",
    "random_epoch, split_datagram_batch_payload, split_datagram_payload, split_kcp_payload,",
    "random_epoch, validated_datagram_batch, split_datagram_payload, split_kcp_payload,"
  ],
  [
    "channel.rs",
    "if let Some(packets) = split_datagram_batch_payload(payload) {",
    "if let Some(packets) = validated_datagram_batch(payload) {"
  ]
]:
    p = root / name
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit('Unexpected datagram iterator anchor: ' + name)
    p.write_text(s.replace(old, new, 1))
p = root / 'wire.rs'
s = p.read_text()
if 'mod pixel3518_batch_iter_tests' in s:
    raise SystemExit('Datagram iterator already present')
p.write_text(s + "\n#[cfg(test)]\nmod pixel3518_batch_iter_tests {\n    use super::*;\n\n    fn compare(payload: &[u8]) {\n        let old = split_datagram_batch_payload(payload);\n        let new = validated_datagram_batch(payload).map(|p| p.collect::<Vec<_>>());\n        assert_eq!(old, new);\n    }\n\n    #[test]\n    fn pixel3518_validated_iterator_matches_allocating_parser() {\n        compare(b\"not a batch\");\n        compare(&DATAGRAM_BATCH_MAGIC);\n        let mut frame = DATAGRAM_BATCH_MAGIC.to_vec();\n        for n in 1..=64usize {\n            let p = vec![n as u8; (n * 17) % 1200 + 1];\n            append_batch_packet(&mut frame, &p);\n            compare(&frame);\n            // Reject malformed suffix before yielding any valid prefix.\n            for tail in [&[0u8][..], &[0, 0][..], &[0xff, 0xff, 1][..]] {\n                let mut bad = frame.clone();\n                bad.extend_from_slice(tail);\n                compare(&bad);\n                assert!(validated_datagram_batch(&bad).is_none());\n            }\n        }\n        for end in 0..frame.len() {\n            compare(&frame[..end]);\n        }\n    }\n\n    #[test]\n    fn pixel3518_batch_iterator_preserves_borrowed_packet_order() {\n        let mut p = DATAGRAM_BATCH_MAGIC.to_vec();\n        append_batch_packet(&mut p, b\"OLUDfirst\");\n        append_batch_packet(&mut p, b\"not UDP\");\n        append_batch_packet(&mut p, b\"OLUDlast\");\n        let d: Vec<_> = validated_datagram_batch(&p).unwrap()\n            .filter_map(split_datagram_payload).collect();\n        assert_eq!(d, [&b\"first\"[..], &b\"last\"[..]]);\n    }\n}\n")
