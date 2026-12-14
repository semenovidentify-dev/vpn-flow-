"""Install 331 only over the complete 329/330 watchdog and journal snippets."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from pixel3629.prepare_power_journal import SERVICE, LOG_NEW, START_NEW, RESET_NEW, one


def patch_service(s):
    if s.count(LOG_NEW) != 1 or s.count(RESET_NEW) != 1 or "Power331" in s:
        raise ValueError("Unexpected watchdog")
    start = START_NEW.index("        fun batteryProperty")
    end = START_NEW.index("        // Baseline for")
    new = START_NEW[:start] + (
        "        fun batteryFields(): String = Power331.read(applicationContext, batteryManager)\n"
    ) + START_NEW[end:]
    changed = one(s, START_NEW, new) + "\n" + (HERE / "Power331.kt").read_text()
    for anchor in ('addLog("power:', "delay(", "launch {", "batteryFields()", "powerSampleAt ="):
        assert changed.count(anchor) == s.count(anchor)
    assert changed.count("context.registerReceiver(null, android.content.IntentFilter(android.content.Intent.ACTION_BATTERY_CHANGED))") == 1
    return changed


def apply(root):
    path = root / SERVICE
    old = path.read_text()
    for marker in ("POWER_SAMPLE_INTERVAL_MS = 5 * 60_000L", "WATCHDOG_INTERVAL_MS = 15_000L"):
        assert old.count(marker) == 1
    path.write_text(patch_service(old))
    print("OBHODUS_331_ANDROID_SOURCE PASS")


if __name__ == "__main__":
    if sys.flags.optimize or len(sys.argv) != 2:
        raise SystemExit("use --self-test or <prepared 330 app> with assertions enabled")
    if sys.argv[1] == "--self-test":
        fixture = START_NEW + "\n" + LOG_NEW + "\n" + RESET_NEW
        out = patch_service(fixture)
        assert out.count('addLog("power:') == 3
        assert 'delay(' not in out and 'launch {' not in out
        try:
            patch_service(out)
        except ValueError:
            pass
        else:
            raise RuntimeError("Applied twice")
        print("OBHODUS_331_POWER_FIXTURE PASS")
    else:
        apply(Path(sys.argv[1]))
