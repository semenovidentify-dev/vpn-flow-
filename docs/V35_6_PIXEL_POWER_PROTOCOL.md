# Pixel 10 physical A/B protocol (V35.3 through V35.6)
Host regression V35.6 run 47947780697: 117 RTC, 201 transport, plus mixed traffic fixture passed. Android run 47948642719. No physical device trace yet. V35.6 changes stalled TCP-only waiting; not normal idle media cadence.
 
Two independent trace configs:
- tools/pixel10-power-10min.pbtxt: battery charge/current/voltage and available rail counters, 1s polling, 10min. All-device power, not app-only. Rail names and availability vary. If rails absent, mark unavailable.
- tools/pixel10-scheduler-30sec.pbtxt: separate short scheduling sample, CPU idle/frequency, suspend and scheduler events. Ring buffer can overwrite early events. Check trace coverage and lost events before calculating rates. Do not compare energy from scheduler-heavy trace with power-only trace.
 
Use local wireless ADB on trusted Wi-Fi (not USB charging), with screen off, same signal conditions, starting battery temperature and workload. Wireless ADB itself may alter Wi-Fi activity; for LTE-only tests do not infer cellular-only results with Wi-Fi debugging active. Use an on-device trace or equivalent controlled offline collection when wireless ADB is incompatible with the intended network. Never fake unplug through dumpsys battery.
 
Example host command (after authorized adb connection, screen off and battery unplugged):
adb shell perfetto --txt -c - -o /data/misc/perfetto-traces/vpnflow-power.perfetto-trace < tools/pixel10-power-10min.pbtxt
adb pull /data/misc/perfetto-traces/vpnflow-power.perfetto-trace ./vpnflow-power.perfetto-trace
 
Use unique filenames per run and keep trace local; it can include process names and system metadata. No traffic payload or application logs requested by these configs. Verify capture actually spans the intended period, charging stayed off and the VPN remained connected. Repeat three times for each same-condition baseline, alternate order and allow device temperature to settle. Report median and spread. Compare screen-off Wi-Fi and cellular separately. Record observed ICE path from tools/pixel10_ice_probe.py, client FPS/batch, app version and APK digest. Charge counter is in microampere-hours; charge delta divided by elapsed hours is whole-device average current. Voltage-weighted current or rail energy requires valid units and complete samples; negative rail deltas/resets are invalid. No automatic root or settings changes.
 
References:
https://perfetto.dev/docs/data-sources/battery-counters
https://perfetto.dev/docs/reference/trace-config-proto
https://developer.android.com/reference/android/os/BatteryManager
