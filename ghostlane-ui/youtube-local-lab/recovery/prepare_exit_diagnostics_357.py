#!/usr/bin/env python3
"""Add on-demand, bounded, privacy-safe Android process exit information to reports.
No persistent logging, crash hooks, telemetry upload, background task or permission.
Only API30+ historical reason codes and age of previous relevant own-process exits.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text()
a='        RustCoreSection.lines(CorePin.COMMIT, OlcboxVpnState.logs.value).forEach(::appendLine)'
b=a+'''
        // An ANR/native crash can erase the in-memory journal. Android retains
        // a bounded per-app exit history; read it only while exporting a report.
        // Never export descriptions, traces, process IDs/names or exact event times.
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            val reasons = runCatching {
                val manager = appContext.getSystemService(android.app.ActivityManager::class.java)
                val now = System.currentTimeMillis()
                manager?.getHistoricalProcessExitReasons(appContext.packageName, 0, 5)
                    .orEmpty().mapNotNull { exit ->
                        val age = now - exit.timestamp
                        if (age < 0L || age > 7L * 24 * 60 * 60 * 1_000L) return@mapNotNull null
                        val label = when (exit.reason) {
                            android.app.ApplicationExitInfo.REASON_ANR -> "anr"
                            android.app.ApplicationExitInfo.REASON_CRASH -> "java_crash"
                            android.app.ApplicationExitInfo.REASON_CRASH_NATIVE -> "native_crash"
                            android.app.ApplicationExitInfo.REASON_LOW_MEMORY -> "low_memory"
                            android.app.ApplicationExitInfo.REASON_EXCESSIVE_RESOURCE_USAGE -> "resource_limit"
                            else -> return@mapNotNull null
                        }
                        "reason=$label age_min=${age / 60_000L} status=${exit.status}"
                    }.take(3)
            }.getOrNull()
            appendLine("--- recent Android process exits (own app) ---")
            when {
                reasons == null -> appendLine("unavailable")
                reasons.isEmpty() -> appendLine("no relevant exit within recent history")
                else -> reasons.forEach(::appendLine)
            }
        }'''
assert s.count(a)==1
assert 'override suspend fun diagnosticsLog(): String = withContext(Dispatchers.IO)' in s
assert 'getHistoricalProcessExitReasons' not in s
p.write_text(s.replace(a,b,1))
print('OBHODUS_357_ON_DEMAND_REDACTED_EXIT_REASON_SOURCE_PASS')
