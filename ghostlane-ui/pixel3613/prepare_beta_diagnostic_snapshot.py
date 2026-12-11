#!/usr/bin/env python3
"""319 candidate: add bounded, user-requested metadata to existing diagnostics."""
from pathlib import Path
import sys
if sys.flags.optimize:
    raise SystemExit("319 requires assertions")
root = Path(sys.argv[1])
p = root / "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/AndroidVpnManager.kt"
s = p.read_text()
edits = [
    ("import android.content.Intent\n", "import android.content.Intent\nimport android.content.IntentFilter\n"),
    ("import android.os.Build\n", "import android.os.Build\nimport android.os.BatteryManager\n"),
    ("import org.olcbox.app.log.CorePin\n", "import org.olcbox.app.log.CorePin\nimport org.olcbox.app.log.BetaDiagnosticSnapshot\n"),
    ("    override suspend fun diagnosticsLog(): String = withContext(Dispatchers.IO) { buildString {\n        // The core writes its own lines through addLog; there are no child-process\n        // core logs to read. The section is the pin and those lines.\n        RustCoreSection.lines(CorePin.COMMIT, OlcboxVpnState.logs.value).forEach(::appendLine)\n    }.trimEnd() }", "    override suspend fun diagnosticsLog(): String = withContext(Dispatchers.IO) { buildString {\n        // A one-shot, local snapshot only when the user requests diagnostics.\n        // No listener registration, network probe, background timer or telemetry.\n        val info = try {\n            @Suppress(\"DEPRECATION\")\n            appContext.packageManager.getPackageInfo(appContext.packageName, 0)\n        } catch (_: Exception) { null }\n        val build = info?.let {\n            if (Build.VERSION.SDK_INT >= 28) it.longVersionCode\n            else {\n                @Suppress(\"DEPRECATION\")\n                it.versionCode.toLong()\n            }\n        }\n        val battery = try {\n            appContext.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))\n        } catch (_: Exception) { null }\n        fun read(key: String): Int? =\n            battery?.getIntExtra(key, Int.MIN_VALUE)?.takeUnless { it == Int.MIN_VALUE }\n        BetaDiagnosticSnapshot.lines(info?.versionName, build, Build.MODEL, Build.VERSION.SDK_INT,\n            read(BatteryManager.EXTRA_TEMPERATURE), read(BatteryManager.EXTRA_LEVEL),\n            read(BatteryManager.EXTRA_SCALE), read(BatteryManager.EXTRA_PLUGGED)).forEach(::appendLine)\n        RustCoreSection.lines(CorePin.COMMIT, OlcboxVpnState.logs.value).forEach(::appendLine)\n    }.trimEnd() }"),
]
for old, new in edits:
    assert s.count(old) == 1, old[:100]
    s = s.replace(old, new, 1)
helper = root / "sharedUI/src/commonMain/kotlin/org/olcbox/app/log/BetaDiagnosticSnapshot.kt"
assert not helper.exists()
assert s.count("BetaDiagnosticSnapshot.lines(") == 1
assert s.count("RustCoreSection.lines(CorePin.COMMIT, OlcboxVpnState.logs.value)") == 1
helper.write_text((Path(__file__).parent / "BetaDiagnosticSnapshot.kt").read_text())
p.write_text(s)
print("OBHODUS_319_BETA_DIAGNOSTIC_SOURCE PASS")
