#!/usr/bin/env python3
"""315 preview preflight: first 250 ms quiet-channel MTS Link Android lab.
Preserve the complete 314 base, stock 100 ms cadence outside the opt-in
mode, and the 2 s forced keyframe deadline. Run on disposable trees.
"""
from pathlib import Path
import ast
import hashlib
import subprocess
import sys

if sys.flags.optimize:
    raise SystemExit("315 preflight requires Python assertions")
base = Path(__file__).resolve().parent
steps = {
    "app": ("pixel3591/prepare_parameters_grid.py",),
    "native": ("pixel3592/prepare_empty_sample_classification.py",
               "pixel3588/prepare_idle_keepalive_lab.py",
               "pixel3593/prepare_adaptive_idle_lab.py"),
}
sheet = "sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/AndroidAppSettingsSheets.kt"
prefix = "olc/olc-vp8channel/src/"
client = "olc/olc-client/src/vp8link.rs"
allowed = {"app": {sheet}, "native": {prefix + n for n in ("channel.rs", "writer.rs", "transport.rs")} | {client}}
tests = {
    "pixel3592_empty_samples_preserve_peer_and_epoch_validation": prefix + "channel.rs",
    "pixel3588_idle_cadence_keeps_forced_keyframes_and_active_deadline": prefix + "writer.rs",
    "pixel3588_relaxed_vp9_resumes_on_work_and_unhealthy_link": prefix + "transport.rs",
    "pixel3593_opt_in_and_stale_peer_cancel_idle_qualification": prefix + "transport.rs",
}
profile = "android-mtslink-vp9-quiet-250ms"

def manifest(mode):
    entries = [(name, hashlib.sha256((base / name).read_bytes()).hexdigest())
               for name in (Path(__file__).name, *steps[mode])]
    identity = "".join(name + "\0" + sha + "\n" for name, sha in entries)
    if mode == "native":
        identity += profile + "\n"
    return hashlib.sha256(identity.encode()).hexdigest(), entries

if sys.argv[1:] == ["--native-test-names"]:
    print("\n".join(tests))
    raise SystemExit(0)
if len(sys.argv) == 2 and sys.argv[1] in ("--manifest-app", "--manifest-native"):
    mode = sys.argv[1].removeprefix("--manifest-")
    digest, entries = manifest(mode)
    print("OBHODUS_315_MANIFEST", mode, digest)
    if mode == "native":
        print("OBHODUS_315_PROFILE", profile)
    for name, sha in entries:
        print(sha, name)
    raise SystemExit(0)
if len(sys.argv) != 3 or sys.argv[1] not in steps:
    raise SystemExit("Expected app|native <prepared-314-tree>")
mode, root = sys.argv[1], Path(sys.argv[2]).resolve()

def snap():
    names = subprocess.check_output(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    ).decode().split("\0")
    return {name: hashlib.sha256((root / name).read_bytes()).digest()
            for name in set(names) if name and (root / name).is_file()}

def run(name, *args):
    ast.parse((base / name).read_text(), filename=name)
    subprocess.run([sys.executable, str(base / name), str(root), *args], check=True)

before = snap()
if mode == "app":
    run(steps[mode][0])
    source = (root / sheet).read_text()
    for title in ("connection", "parameters"):
        expected = ("Text(stringResource(Res.string.obhodus_pdf_" + title +
                    "), color = scheme.onSurfaceVariant,\n"
                    "                style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(start = 12.dp, bottom = 8.dp))")
        assert source.count(expected) == 1, title
    assert ".padding(start = 20.dp, end = 20.dp, bottom = 52.dp)" in source
    print("OBHODUS_315_SETTINGS_GRID PASS")
else:
    writer = (root / (prefix + "writer.rs")).read_text()
    assert "relaxed_keepalive_every" not in writer
    assert "mod pixel3589_epoch_energy_tests" in (root / (prefix + "channel.rs")).read_text()
    run(steps[mode][0])
    # The 3593 generator applies 3588 itself. Both are bound to the manifest.
    ast.parse((base / steps[mode][1]).read_text(), filename=steps[mode][1])
    run(steps[mode][2], "--idle-ms", "250", "--enable-android-mtslink")
    writer = (root / (prefix + "writer.rs")).read_text()
    assert "KEEPALIVE_IDLE: i64 = 100_000_000" in writer
    assert "FORCE_KEEPALIVE: i64 = 2_000_000_000" in writer
    assert "250_000_000i64 / frame_interval" in writer
    channel = (root / (prefix + "channel.rs")).read_text()
    assert "idle_lab_enabled: false" in channel
    assert "Duration::from_secs(5)" in channel
    assert "Duration::from_secs(3)" in channel
    assert "fn idle_reservation(&self) -> (u32, bool)" in channel
    link = (root / client).read_text()
    assert '#[cfg(target_os = "android")]\n        if cfg.engine_name().ok() == Some(crate::config::ENGINE_MTSLINK) && carrier == Carrier::Vp9 {' in link
    for name, path in tests.items():
        assert (root / path).read_text().count("fn " + name + "(") == 1, name
    assert "fn pixel353_idle_clock_preserves_carrier_and_wakes_datagram(" in (root / (prefix + "transport.rs")).read_text()
    print("OBHODUS_315_PROFILE", profile)

after = snap()
changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
assert changed == allowed[mode], (sorted(changed), sorted(allowed[mode]))
subprocess.run(["git", "-C", str(root), "diff", "--check"], check=True)
print("OBHODUS_315_SOURCE_PREFLIGHT", mode, "PASS", manifest(mode)[0])
