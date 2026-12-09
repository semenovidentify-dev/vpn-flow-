#!/usr/bin/env python3
"""308: avoid copying already fitting DNS responses on FWD_UDP."""
from pathlib import Path
import sys
p = Path(sys.argv[1]) / "olc/olc-client/src/dns.rs"
s = p.read_text()
for old, new in [
    ("/// An answer back as if it came down the lane; cut to what a `FWD_UDP`\n", "// Borrow responses already within the FWD_UDP size bound. Only oversized\n// responses need an owned, edited TC answer; preserve the public API.\nfn response_for_fwd(resp: &[u8], cap: usize) -> Option<std::borrow::Cow<'_, [u8]>> {\n    if resp.len() <= cap {\n        Some(std::borrow::Cow::Borrowed(resp))\n    } else {\n        truncate_response(resp, cap).map(std::borrow::Cow::Owned)\n    }\n}\n\n/// An answer back as if it came down the lane; cut to what a `FWD_UDP`\n"),
    ("            if let Some(cut) = truncate_response(resp, crate::udp::fwd_max_reply(named)) {\n                reply.deliver(from, DNS_PORT, &cut);\n            }", "            if let Some(cut) = response_for_fwd(resp, crate::udp::fwd_max_reply(named)) {\n                reply.deliver(from, DNS_PORT, cut.as_ref());\n            }"),
    ("    #[test]\n    fn a_large_answer_is_cut_to_its_question_with_tc() {", "    #[test]\n    fn pixel3532_fwd_dns_response_borrows_only_unchanged_bytes() {\n        let q = query(\"many.example\");\n        let mut response = q.clone();\n        response[2] |= 0x80;\n        response[7] = 100;\n        response.extend(std::iter::repeat_n(0u8, 1600));\n        for data in [&[][..], &[1u8, 2, 3][..], q.as_slice(), response.as_slice()] {\n            for cap in [0, 1, 11, 12, q.len(), 512, 1493, data.len(), 65535] {\n                let reference = truncate_response(data, cap);\n                let actual = response_for_fwd(data, cap);\n                assert_eq!(actual.as_deref(), reference.as_deref());\n                if data.len() <= cap {\n                    assert!(matches!(actual, Some(std::borrow::Cow::Borrowed(_))));\n                    assert_eq!(response_for_fwd(data, cap).unwrap().as_ptr(), data.as_ptr());\n                } else if actual.is_some() {\n                    assert!(matches!(actual, Some(std::borrow::Cow::Owned(_))));\n                }\n            }\n        }\n    }\n\n    #[test]\n    fn a_large_answer_is_cut_to_its_question_with_tc() {"),
]:
    if s.count(old) != 1:
        raise SystemExit("Unexpected 3532 anchor: " + old[:100])
    s = s.replace(old, new, 1)
p.write_text(s)
