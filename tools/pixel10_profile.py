#!/usr/bin/env python3
"""Read-only, host-side Android performance sampler. No app modifications."""
import argparse
import csv
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

PACKAGE = "org.proofkit.app.vpnflowtheme"
TARGETS = {
    "normal": PACKAGE,
    "lab": "org.proofkit.app.vpnflowprofile",
    "lab341": "org.proofkit.app.vpnflowlab341",
    "connection": "org.proofkit.app.vpnflowconnection34",
    "pixel35": "org.proofkit.app.vpnflowpixel35",
    "pixel351": "org.proofkit.app.vpnflowpixel351",
    "pixel352": "org.proofkit.app.vpnflowpixel352",
    "pixel353": "org.proofkit.app.vpnflowpixel353",
    "pixel354": "org.proofkit.app.vpnflowpixel354",
    "pixel355": "org.proofkit.app.vpnflowpixel355",
    "pixel356": "org.proofkit.app.vpnflowpixel356",
}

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

def memory_pid(output, package):
    # The first memory figures belong to the first process header. Do not
    # label a secondary process as the app or compare across process restarts.
    headers = re.findall(r"^\*\* MEMINFO in pid (\d+) \[([^\]]+)\] \*\*\s*$", output, re.MULTILINE)
    if len(headers) != 1 or headers[0][1] != package:
        return None
    return int(headers[0][0])


def native_heap_pss(output):
    return first_int(r"^\s*Native Heap:\s*([\d,]+)", output)

def activity_objects(output):
    # Android meminfo Objects table; counts are process-local, not task count.
    return (
        first_int(r"\bActivities:\s*([\d,]+)", output),
        first_int(r"\bViewRootImpl:\s*([\d,]+)", output),
        first_int(r"\bAppContexts:\s*([\d,]+)", output),
    )

def apk_digest(output):
    match = re.match(r"^([a-fA-F0-9]{64})\s+", output)
    return match.group(1).lower() if match else None

def base_apk_path(output):
    paths = [line.removeprefix("package:") for line in output.splitlines()
             if line.startswith("package:") and line.endswith("/base.apk")]
    return paths[0] if len(paths) == 1 else None

def cpu(output, package=PACKAGE):
    values = re.findall(
        r"^\s*([\d.]+)%\s+\d+/" + re.escape(package)
        + r"(?::[^\s:]+)?:", output, re.MULTILINE
    )
    return round(sum(map(float, values)), 2) if values else None

def frame_counts(output):
    return (
        first_int(r"^\s*Total frames rendered:\s*(\d+)", output),
        first_int(r"^\s*Janky frames:\s*(\d+)", output),
    )

def graphics_pid(output, package):
    return first_int(r"^\*\* Graphics info for pid (\d+) \[" + re.escape(package) + r"\] \*\*\s*$", output)

def screen_status(power_output, display_output):
    wake = re.search(r"mWakefulness=(Awake|Asleep|Dozing)", power_output, re.I)
    states = re.findall(r"mScreenState=(ON|OFF)", display_output, re.I)
    if not states:
        states = re.findall(r"\bstate=(ON|OFF)\b", display_output, re.I)
    if not wake or not states:
        return "unknown"
    if all(state.upper() == "OFF" for state in states) and wake.group(1).lower() in ("asleep", "dozing"):
        return "off"
    if any(state.upper() == "ON" for state in states) or wake.group(1).lower() == "awake":
        return "on"
    return "unknown"


def thread_snapshot(pid):
    names = shell("sh", "-c",
                  f'for f in /proc/{pid}/task/*/comm; do [ -r "$f" ] && cat "$f"; done').splitlines()
    names = [name.strip() for name in names if name.strip()]
    runtime = sum(bool(re.search(r"tokio|ghostlane|xray|olcrtc|rust", name, re.I))
                  for name in names)
    return len(names), runtime, ";".join(sorted(set(names)))


def self_test():
    assert memory(" TOTAL PSS: 12,345 TOTAL RSS: 23,456") == (12345, 23456)
    assert memory("  TOTAL  1234  5678") == (1234, None)
    assert memory("No process found") == (None, None)
    assert memory_pid("** MEMINFO in pid 123 [" + PACKAGE + "] **\n", PACKAGE) == 123
    assert memory_pid("** MEMINFO in pid 124 [" + PACKAGE + ":vpn] **\n", PACKAGE) is None
    assert memory_pid("** MEMINFO in pid 123 [" + PACKAGE + "] **\n"
                      "** MEMINFO in pid 124 [" + PACKAGE + ":vpn] **\n", PACKAGE) is None
    assert memory_pid("No process found", PACKAGE) is None
    assert native_heap_pss("  Native Heap: 12,345\n") == 12345
    assert native_heap_pss(" Native Heap  987 654") is None
    assert activity_objects("  Views: 100   ViewRootImpl: 2\n  AppContexts: 3   Activities: 1") == (1, 2, 3)
    assert activity_objects("No process found") == (None, None, None)
    assert activity_objects("  Activities: 0") == (0, None, None)
    assert apk_digest("a" * 64 + "  /data/app/base.apk\n") == "a" * 64
    assert apk_digest("permission denied") is None
    assert base_apk_path("package:/data/app/base.apk\npackage:/data/app/split.apk\n") == "/data/app/base.apk"
    assert base_apk_path("package:/data/app/split.apk") is None
    assert cpu("  12.5% 123/" + PACKAGE + ": 8% user\n"
               "  2% 124/" + PACKAGE + ":vpn: 2% user\n"
               "  99% 111/" + PACKAGE + "other: 99% user") == 14.5
    assert cpu("  0% 123/" + PACKAGE + ": 0% user") == 0
    assert cpu("unavailable") is None
    assert frame_counts("Total frames rendered: 120\nJanky frames: 4 (3%)") == (120, 4)
    lab = TARGETS["lab"]
    for target in ("connection", "pixel35", "pixel351", "pixel352", "pixel353", "pixel354", "pixel355", "pixel356"):
        package = TARGETS[target]
        assert memory_pid("** MEMINFO in pid 42 [" + package + "] **", package) == 42
        assert cpu("  3% 42/" + PACKAGE + ": 3% user", package) is None
    lab341 = TARGETS["lab341"]
    assert lab341 == "org.proofkit.app.vpnflowlab341"
    assert cpu("  3% 123/" + lab341 + ": 3% user", lab341) == 3
    assert cpu("  3% 123/" + PACKAGE + ": 3% user", lab341) is None
    assert cpu("  3% 123/" + lab + ": 3% user", lab) == 3
    assert cpu("  3% 123/" + PACKAGE + ": 3% user", lab) is None
    assert graphics_pid("** Graphics info for pid 123 [" + lab + "] **\n", lab) == 123
    assert graphics_pid("** Graphics info for pid 123 [" + PACKAGE + "] **\n", lab) is None
    assert graphics_pid("No process found", lab) is None
    assert screen_status("mWakefulness=Asleep", "mScreenState=OFF") == "off"
    assert screen_status("mWakefulness=Asleep", "Display Power: state=OFF") == "off"
    assert screen_status("mWakefulness=Awake", "mScreenState=ON") == "on"
    assert screen_status("mWakefulness=Asleep", "mScreenState=ON") == "on"
    assert screen_status("unknown", "unknown") == "unknown"
    print("Parser self-test passed")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--label", choices=["idle", "connected-idle", "connected-load", "ui", "screen-off"])
    parser.add_argument("--target", choices=TARGETS, default="normal", help="Installed VPN Flow edition")
    parser.add_argument("--samples", type=int, default=6)
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--revision", help="Git commit of the installed APK")
    parser.add_argument("--expected-apk-sha256", help="Require the installed base APK to match this SHA-256")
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
    package = TARGETS[args.target]
    package_info = shell("dumpsys", "package", package)
    version = first_int(r"\bversionCode=(\d+)", package_info)
    if version is None:
        sys.exit("VPN Flow package not found")
    build_id = shell("getprop", "ro.build.id").strip()
    patch_level = shell("getprop", "ro.build.version.security_patch").strip()
    expected = args.expected_apk_sha256
    if expected and not re.fullmatch(r"[a-fA-F0-9]{64}", expected):
        parser.error("--expected-apk-sha256 must be 64 hexadecimal characters")
    installed_digest = None
    if expected:
        base = base_apk_path(shell("pm", "path", package))
        if not base:
            sys.exit("Unable to identify a unique installed base APK")
        installed_digest = apk_digest(shell("sha256sum", shlex.quote(base)))
        if installed_digest != expected.lower():
            sys.exit("Installed APK hash does not match the requested candidate")
    fields = ["label", "sample", "elapsed_s", "model", "sdk", "abi",
              "build_id", "security_patch", "page_size", "package", "version_code", "revision",
              "verified_base_apk_sha256", "screen_state", "memory_pid", "thread_count",
              "runtime_named_thread_count", "thread_names", "pss_kib", "rss_kib", "native_heap_pss_kib",
              "cpu_percent_recent", "thermal_status", "graphics_pid", "frames_total", "janky_frames",
              "activity_objects", "view_root_objects", "app_context_objects"]
    start = time.monotonic()
    # Do not reset counters, change system settings, capture traffic or collect logs.
    # Compare memory/object counts only for a matching nonempty memory_pid.
    # gfxinfo counters are cumulative; compare deltas only for matching nonempty graphics_pid and nondecreasing counters.
    with args.out.open("x", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        for i in range(args.samples):
            if i:
                time.sleep(max(0, start + i * args.interval - time.monotonic()))
            mem = shell("dumpsys", "meminfo", package)
            mem_pid = memory_pid(mem, package)
            screen = screen_status(shell("dumpsys", "power"), shell("dumpsys", "display"))
            if args.label == "screen-off" and screen != "off":
                sys.exit(f"Screen-off sample refused: display/wakefulness state is {screen}, not verified off")
            thread_count, runtime_threads, thread_names_value = (
                thread_snapshot(mem_pid) if mem_pid is not None else (None, None, None)
            )
            pss, rss = memory(mem) if mem_pid is not None else (None, None)
            native_pss = native_heap_pss(mem) if mem_pid is not None else None
            activities, roots, contexts = activity_objects(mem) if mem_pid is not None else (None, None, None)
            recent_cpu = cpu(shell("dumpsys", "cpuinfo"), package)
            thermal = first_int(r"^\s*Thermal Status:\s*(\d+)", shell("dumpsys", "thermalservice"))
            gfx = shell("dumpsys", "gfxinfo", package)
            pid = graphics_pid(gfx, package)
            frames, jank = frame_counts(gfx)
            writer.writerow(dict(zip(fields, [
                args.label, i + 1, round(time.monotonic() - start, 1),
                model, sdk, abi, build_id, patch_level, page_size, package, version, args.revision,
                installed_digest, screen, mem_pid, thread_count, runtime_threads, thread_names_value,
                pss, rss, native_pss, recent_cpu, thermal, pid, frames, jank,
                activities, roots, contexts
            ])))
            out.flush()
    print(f"Saved {args.out}; empty values mean unavailable, not zero.")

if __name__ == "__main__":
    main()
