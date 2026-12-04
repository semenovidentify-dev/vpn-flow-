#!/usr/bin/env python3
"""Read-only, host-side Android performance sampler. No app modifications."""
import argparse
import csv
import re
import subprocess
import sys
import time
from pathlib import Path

PACKAGE = "org.proofkit.app.vpnflowtheme"

def shell(*args):
    return subprocess.run(
        ["adb", "shell", *args], check=True, capture_output=True,
        text=True, timeout=30
    ).stdout

def first_int(pattern, value):
    match = re.search(pattern, value, re.MULTILINE)
    return int(match.group(1).replace(",", "")) if match else None

def memory(output):
    pss = first_int(r"^\s*TOTAL PSS:\s*([\d,]+)", output)
    rss = first_int(r"\bTOTAL RSS:\s*([\d,]+)", output)
    if pss is None:
        pss = first_int(r"^\s*TOTAL\s+([\d,]+)\s+", output)
    return pss, rss

def cpu(output):
    values = re.findall(
        r"^\s*([\d.]+)%\s+\d+/" + re.escape(PACKAGE)
        + r"(?::[^\s:]+)?:", output, re.MULTILINE
    )
    return round(sum(map(float, values)), 2) if values else None

def frame_counts(output):
    return (
        first_int(r"^\s*Total frames rendered:\s*(\d+)", output),
        first_int(r"^\s*Janky frames:\s*(\d+)", output),
    )

def self_test():
    assert memory(" TOTAL PSS: 12,345 TOTAL RSS: 23,456") == (12345, 23456)
    assert memory("  TOTAL  1234  5678") == (1234, None)
    assert memory("No process found") == (None, None)
    assert cpu("  12.5% 123/" + PACKAGE + ": 8% user\n"
               "  2% 124/" + PACKAGE + ":vpn: 2% user\n"
               "  99% 111/" + PACKAGE + "other: 99% user") == 14.5
    assert cpu("  0% 123/" + PACKAGE + ": 0% user") == 0
    assert cpu("unavailable") is None
    assert frame_counts("Total frames rendered: 120\nJanky frames: 4 (3%)") == (120, 4)
    print("Parser self-test passed")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--label", choices=["idle", "connected-idle", "connected-load", "ui", "screen-off"])
    parser.add_argument("--samples", type=int, default=6)
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--revision", help="Git commit of the installed APK")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if not args.label or not args.out or not args.revision or not re.fullmatch(r"[a-f0-9]{7,40}", args.revision) or args.samples < 1 or args.interval < 15:
        parser.error("Provide --label, --revision (Git SHA) and --out; samples >= 1, interval >= 15 seconds")
    model = shell("getprop", "ro.product.model").strip()
    sdk = shell("getprop", "ro.build.version.sdk").strip()
    abi = shell("getprop", "ro.product.cpu.abi").strip()
    page_size = shell("getconf", "PAGE_SIZE").strip()
    if model != "Pixel 10" or sdk != "37" or abi != "arm64-v8a":
        sys.exit(f"Expected Pixel 10 / API 37 / ARM64, found {model} / {sdk} / {abi}")
    package_info = shell("dumpsys", "package", PACKAGE)
    version = first_int(r"\bversionCode=(\d+)", package_info)
    if version is None:
        sys.exit("VPN Flow package not found")
    fields = ["label", "sample", "elapsed_s", "model", "sdk", "abi",
              "page_size", "version_code", "revision", "pss_kib", "rss_kib",
              "cpu_percent_recent", "thermal_status", "frames_total", "janky_frames"]
    start = time.monotonic()
    # Do not reset counters, change system settings, capture traffic or collect logs.
    # gfxinfo counters are cumulative; compare deltas only within the same process.
    with args.out.open("x", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        for i in range(args.samples):
            if i:
                time.sleep(max(0, start + i * args.interval - time.monotonic()))
            pss, rss = memory(shell("dumpsys", "meminfo", PACKAGE))
            recent_cpu = cpu(shell("dumpsys", "cpuinfo"))
            thermal = first_int(r"^\s*Thermal Status:\s*(\d+)", shell("dumpsys", "thermalservice"))
            frames, jank = frame_counts(shell("dumpsys", "gfxinfo", PACKAGE))
            writer.writerow(dict(zip(fields, [
                args.label, i + 1, round(time.monotonic() - start, 1),
                model, sdk, abi, page_size, version, args.revision, pss, rss, recent_cpu,
                thermal, frames, jank
            ])))
            out.flush()
    print(f"Saved {args.out}; empty values mean unavailable, not zero.")

if __name__ == "__main__":
    main()
