# Pixel 10 background heat audit
V10 is the phone-confirmed baseline. V11 is a candidate until installed and tested.
No root, no production instrumentation, no traffic payload capture. A Perfetto trace
does contain system process and thread metadata: keep it private.

## Capture
Use Pixel 10 / Android 17. On the Mac with ADB connected to one device, from
the repository root, run:
```sh
adb shell getprop ro.product.model
adb shell getprop ro.build.version.sdk
adb shell perfetto --txt -c - -o /data/misc/perfetto-traces/vpnflow-background.perfetto-trace < tools/pixel10_background.pbtxt
adb pull /data/misc/perfetto-traces/vpnflow-background.perfetto-trace ./vpnflow-background.perfetto-trace
```
Rename the local trace after each run; do not overwrite a comparison. The capture
is 60 seconds; repeat with the same connection/server/profile, comparable signal,
screen state, workload and starting temperature. Disconnect VPN before changing
its version; do not run the lab and normal VPN concurrently. Avoid charging or
USB-induced wakefulness for separate long battery tests; this short trace is
diagnostic, not a battery-life benchmark.

Record four conditions, at least three repeats each when feasible:
- Wi-Fi, VPN off and connected-idle.
- LTE, VPN off and connected-idle.
- Repeat with a fixed, identical foreground network workload while VPN stays in
  the background if idle heat does not reproduce the field report.
- Compare V10 with V11 only after verifying the installed version and APK hash.

Open the trace locally in Android Studio or https://ui.perfetto.dev/; use power
rails and scheduling. Missing rail data is unknown, not zero. Rail energy is
system-wide; compare controlled off/on differences, not per-app attribution.

## Native thread audit
Use Trace Processor SQL to rank actual scheduled CPU time (not thread count):
```sql
SELECT p.name AS process, t.name AS thread, t.tid,
       ROUND(SUM(s.dur)/1000000.0, 1) AS cpu_ms,
       COUNT(*) AS slices
FROM sched s
JOIN thread t USING (utid)
JOIN process p USING (upid)
WHERE s.dur > 0 AND
  (p.name = 'org.proofkit.app.vpnflowtheme' OR
   p.name GLOB 'org.proofkit.app.vpnflowtheme:*' OR
   p.name = 'org.proofkit.app.vpnflowprofile' OR
   p.name GLOB 'org.proofkit.app.vpnflowprofile:*')
GROUP BY p.upid, t.utid
ORDER BY cpu_ms DESC;
```
Inspect CPU scheduling, thread wakeups, frequency and modem/CPU rails over the
same interval. Do not equate parked Tokio threads with load, scheduler slices
with wakeups, or modem energy with VPN CPU energy. If trace buffers lost data,
repeat with suitable buffer sizes rather than interpreting missing events.

Current source audit: watchdog delay 15 s, local SOCKS5 greeting (no remote
payload), generation/cancellation guards, manual room periodic refresh already
skipped, startup wake lock released after startup. Do not remove the liveness
probe or alter WebRTC timers without a trace and recovery tests.

Only if runtime worker activity materially contributes to CPU usage, test
one isolated native change with the same pinned source and compare throughput,
latency, reconnect, screen-off stability and energy. Otherwise focus on the
identified cause rather than forcing CPU affinity or changing worker counts.

References:
- https://developer.android.com/studio/profile/power-profiler
- https://perfetto.dev/docs/getting-started/android-trace-analysis
- https://perfetto.dev/docs/getting-started/periodic-trace-snapshots
- https://perfetto.dev/docs/data-sources/cpu-scheduling
