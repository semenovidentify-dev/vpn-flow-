#!/usr/bin/env python3
"""327 experimental ARM CRC32C: preserve safe KCP crate and exact wire format."""
import hashlib
from pathlib import Path
import sys
BASE = {
    "Cargo.toml": "bcceabbac5a3c946e6dd7d16ac5844afa7984c50068ac20f078ea8fc5456e6bc",
    "Cargo.lock": "e15db620f3f5895f7bc9fbd58736ffb418c4523c82252dc06e5a6ba19181bf0b",
    "olc/olc-kcp/Cargo.toml": "b264123e0c5543be8bf0ed2acb9293b842d7da5e837fbee058f228831c7edb58",
    "olc/olc-kcp/src/lib.rs": "f8280d21d6b05d038818af8efb575e2126a6081975c2d7fd6fd5e78fd09cc335",
    "olc/olc-kcp/src/link.rs": "ee1c163be0ede51996231feb49110835850d1949393e87bd5d1de6e20af5a1c8",
}
CRATE = "olc/olc-crc32c-arm"
SCOPE = (set(BASE) - {"olc/olc-kcp/src/lib.rs"}) | {CRATE + "/Cargo.toml", CRATE + "/src/lib.rs"}
TOML = """[package]
name = "olc-crc32c-arm"
version = "0.1.0"
edition.workspace = true
rust-version.workspace = true
license = "Apache-2.0"
publish = false
"""
RUST = """//! Narrow ARM64 CRC32C hardware boundary; no pointers or external dependencies.
#![deny(unsafe_op_in_unsafe_fn)]

/// Returns None unless the CPU/OS advertises the CRC extension.
/// Caller retains its existing portable implementation.
#[inline]
pub fn checksum(data: &[u8]) -> Option<u32> {
    #[cfg(target_arch = "aarch64")]
    {
        if std::arch::is_aarch64_feature_detected!("crc") {
            // SAFETY: runtime detection confirms the sole required CPU feature.
            // No raw pointers, all input reads are bounded slice operations.
            return Some(unsafe { hardware(data) });
        }
    }
    let _ = data;
    None
}

#[cfg(target_arch = "aarch64")]
#[target_feature(enable = "crc")]
unsafe fn hardware(data: &[u8]) -> u32 {
    use core::arch::aarch64::{__crc32cb, __crc32cd};
    let mut crc = !0u32;
    let mut chunks = data.chunks_exact(8);
    for chunk in &mut chunks {
        let word = u64::from_le_bytes(chunk.try_into().expect("8-byte chunk"));
        // SAFETY: this function is executed only with CRC support.
        crc = unsafe { __crc32cd(crc, word) };
    }
    for &byte in chunks.remainder() {
        // SAFETY: same feature guard; byte is a value, not a pointer.
        crc = unsafe { __crc32cb(crc, byte) };
    }
    !crc
}

#[cfg(test)]
mod tests {
    use super::*;
    fn reference(data: &[u8]) -> u32 {
        let mut crc = !0u32;
        for &b in data {
            crc ^= u32::from(b);
            for _ in 0..8 {
                crc = (crc >> 1) ^ (0x82F63B78u32 & (0u32.wrapping_sub(crc & 1)));
            }
        }
        !crc
    }
    #[test]
    fn pixel3625_hardware_matches_castagnoli_reference() {
        #[cfg(target_arch = "aarch64")]
        {
            assert!(std::arch::is_aarch64_feature_detected!("crc"), "ARM test runner must exercise hardware");
            assert_eq!(checksum(b"123456789"), Some(0xE3069283));
            let bytes: Vec<u8> = (0..4104u32).map(|i| (i.wrapping_mul(2654435761) >> 11) as u8).collect();
            for offset in 0..8 {
                for len in 0..=2048 {
                    let data = &bytes[offset..offset+len];
                    assert_eq!(checksum(data), Some(reference(data)), "offset={offset} len={len}");
                }
                let data = &bytes[offset..offset+4096];
                assert_eq!(checksum(data), Some(reference(data)));
            }
        }
        #[cfg(not(target_arch = "aarch64"))]
        {
            assert_eq!(reference(b"123456789"), 0xE3069283);
            assert_eq!(checksum(b"123456789"), None);
        }
    }
}
"""
def one(s, old, new):
    assert s.count(old) == 1, old[:100]
    return s.replace(old, new, 1)

def apply(root):
    root = Path(root)
    for name, digest in BASE.items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest() == digest, name
    assert not (root/CRATE).exists()
    assert "#![forbid(unsafe_code)]" in (root/"olc/olc-kcp/src/lib.rs").read_text()
    p = root/"Cargo.toml"
    p.write_text(one(p.read_text(), '    "olc/olc-kcp",\n', '    "olc/olc-crc32c-arm",\n    "olc/olc-kcp",\n'))
    p = root/"olc/olc-kcp/Cargo.toml"
    p.write_text(one(p.read_text(), "[dependencies]\n", '[dependencies]\nolc-crc32c-arm = { path = "../olc-crc32c-arm" }\n'))
    p = root/"Cargo.lock"
    s = p.read_text()
    start = '[[package]]\nname = "olc-kcp"\nversion = "0.1.0"\ndependencies = [\n'
    s = one(s, start, start + ' "olc-crc32c-arm",\n')
    # Keep alphabetic package order. Local package has no source or checksum.
    marker = '[[package]]\nname = "olc-dion"\n'
    s = one(s, marker, '[[package]]\nname = "olc-crc32c-arm"\nversion = "0.1.0"\n\n' + marker)
    p.write_text(s)
    p = root/"olc/olc-kcp/src/link.rs"
    s = p.read_text()
    s = one(s, "pub fn crc32c(data: &[u8]) -> u32 {\n", """pub fn crc32c(data: &[u8]) -> u32 {
    if let Some(crc) = olc_crc32c_arm::checksum(data) {
        return crc;
    }
    crc32c_portable(data)
}

fn crc32c_portable(data: &[u8]) -> u32 {
""")
    marker = "    #[test]\n    fn wrap_then_unwrap() {"
    s = one(s, marker, """    #[test]
    fn pixel3625_dispatch_matches_portable_for_packet_sizes() {
        let bytes: Vec<u8> = (0..4104u32).map(|i| (i.wrapping_mul(2654435761) >> 11) as u8).collect();
        for offset in 0..8 {
            for len in 0..=2048 {
                let data = &bytes[offset..offset+len];
                assert_eq!(crc32c(data), crc32c_portable(data), "offset={offset} len={len}");
            }
        }
    }

""" + marker)
    s = one(s, marker, """    // Isolated release-mode measurement; never assert wall-clock speed in CI.
    #[test]
    #[ignore]
    fn pixel3625_crc_microbench() {
        use std::{hint::black_box, time::Instant};
        assert!(olc_crc32c_arm::checksum(b"probe").is_some(), "hardware runner required");
        let bytes: Vec<u8> = (0..4096u32).map(|i| (i.wrapping_mul(2654435761) >> 11) as u8).collect();
        for size in [24usize, 64, 512, 1400, 2048] {
            let count = 100_000usize;
            let run = |fun: fn(&[u8]) -> u32| {
                let start = Instant::now();
                let mut acc = 0u32;
                for i in 0..count {
                    let off = i & 127;
                    acc ^= black_box(fun(black_box(&bytes[off..off+size])));
                }
                (start.elapsed().as_nanos(), black_box(acc))
            };
            let mut portable = Vec::new();
            let mut dispatched = Vec::new();
            for i in 0..7 {
                let (a,b) = if i % 2 == 0 {
                    (run(crc32c_portable), run(crc32c))
                } else {
                    let b = run(crc32c);
                    (run(crc32c_portable), b)
                };
                assert_eq!(a.1, b.1);
                portable.push(a.0);
                dispatched.push(b.0);
            }
            portable.sort_unstable();
            dispatched.sort_unstable();
            println!("OBHODUS_CRC_BENCH size={} iterations={} portable_ns={} dispatch_ns={}",
                size, count, portable[3], dispatched[3]);
        }
    }

""" + marker)
    p.write_text(s)
    (root/CRATE/"src").mkdir(parents=True)
    (root/CRATE/"Cargo.toml").write_text(TOML)
    (root/CRATE/"src/lib.rs").write_text(RUST)
    print("OBHODUS_3625_CRC_SOURCE PASS")
if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.flags.optimize:
        raise SystemExit("use exact reconstructed tree")
    apply(Path(sys.argv[1]).resolve())
