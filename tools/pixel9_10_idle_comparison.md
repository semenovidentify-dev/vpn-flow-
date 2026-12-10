# Pixel 9 / Pixel 10 — controlled background drain comparison (313)
The report from 35.6.29 is a serious signal, not attribution. Compare OFF, 35.6.29 and the future 35.6.313 separately on each physical phone; do not install or compile 313 without explicit permission. Do not mix phones, Android builds or carriers in one pair. Test LTE and Wi-Fi independently. For each condition repeat at least three times with same location/signal, server, screen off, starting charge/temperature, comparable notification workload and no charging. Use natural 2–6h idle, not forced Doze; record actual elapsed time and spontaneous disconnect/reconnect. 
## Read-only endpoint snapshots
On Mac/PC, one device selected with adb -s SERIAL. At both ends record:
```sh
adb shell getprop ro.product.model
adb shell getprop ro.build.version.sdk
adb shell getprop ro.build.fingerprint
adb shell settings get global boot_count
adb shell cat /proc/uptime
adb shell dumpsys battery
adb shell dumpsys power
```
Keep outputs locally. Battery 'Charge counter' if present/valid is normally in microampere-hours; report delta / 1000 / elapsed hours (mAh/h) as whole-device net charge loss; battery level delta is percentage points/hour, not an app-specific measure. Missing or invalid values are unknown. Verify not charging at endpoints, same boot and no charging/screen usage between. Prefer wireless ADB for brief endpoint captures and disconnect it for the interval; avoid USB power and periodic polling. These endpoint observations cannot independently prove the screen was off or no charging happened throughout; note deviations. Record exact APK version and SHA256 from installed base if accessible, same room settings without copying secrets. Do not reset batterystats or change system battery policies.
## Separate short diagnostic captures
Use tools/pixel10_background.pbtxt on both phones, 60s each, three paired idle off/on captures; not a battery-life benchmark. Inspect supported CPU/modem rails, sched slices and wakeup events independently. Missing rail = unknown. Compare CPU time and modem energy; if elevated modem but low CPU, prioritize bidirectional carrier timing on a controlled peer; if CPU high, profile actual hot functions, not thread counts. In 313, VPNFlowPower five-minute logs reuse watchdog TUN reads; low TUN traffic with high modem energy is a useful clue, not proof of cause. No network payload capture or room credentials needed. Do not remove ICE/RTCP/keepalive intervals or disable reception in idle until a compatibility-safe measured A/B exists.
