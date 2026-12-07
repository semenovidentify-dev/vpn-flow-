# VPN Flow V34 Performance & Stability

V33 base a850ce4b1ddee460cd422823fdd32e1a860360f7. Ghostlane Android 9bde5e4c023a96cabc04d43f3a111f9c5d7b433c, xray-rust b51b37cbe3cb19332cae0e3a7e1c57b81fa19546. Single experimental ARM64 build with a disposable signer. Preserve the import key and split-tunnel settings before reinstalling.

## Mixed traffic

The pinned MTS adapter always acknowledged active-line writes, even when str0m refused every packet of the VP9 sample at its 256-packet backlog limit. V33 discarded the refused UDP batch and advanced the RTP sequence, timestamp and picture ID. V34 propagates the all-or-nothing refusal to the writer and commits packetizer state only after that check. A small KCP/ACK sample can use space left after a large UDP batch was refused. Control priority, per-route FIFO, epoch cleanup, 60 KiB ceiling, and the 4096-datagram queue are preserved. VP9 fragment construction now reserves header and payload in one allocation. Device-level CPU, memory and power effects are unknown.

Rust 1.96.0 host test uses the real Channel, MTS session, VP9 packetizer, str0m SendLine and a loopback fake SFU. Each scenario starts with 128 queued 1200-byte UDP payloads and one reliable stream request. A simulated clock advances at 30 Hz. In the pressure case only two RTP slots remain on each of the first two ticks. We count IDs at admission to the local RTP queue, including the underlying refusal counter to detect false success. Goodput is admitted UDP payload bits divided by simulated time through the last admission. Percentiles use admitted IDs only. They exclude packetization after the measured boundary, air time, the server and its reply.

| Scenario | Admitted | Missing | p50/p95/p99, ticks | Goodput, Mbps | Peak RTP packets | First KCP tick |
|---|---:|---:|---|---:|---:|---:|
| Unrestricted V33 and V34 | 128 | 0 | 1/2/2 | 12.288 | 53 | 0 |
| Two constrained ticks V33 | 28 | 100 | 2/2/2 | 2.688 | 256 | 0 |
| Two constrained ticks V34 | 128 | 0 | 2/3/3 | 9.216 | 255 | 0 |

Zero observed inversions and duplicates in all scenarios. V33 reported two false successes under pressure. The V34 RTP numbering probe stayed identical across both refusals. The 19-tick result from the prior 1024-datagram experiment remains a separate case. The V27 break can delay a size or route boundary until the next tick. Removing it outright permits a large drain while holding the channel mutex and can move a burst into WebRTC. This release keeps that limit. Sustained congestion can still fill the queue or delay KCP retransmissions. KCP's existing data and ACK policies continue to rely on its recovery behavior. MTS also consumes samples while the line is unbound or down per its existing lifecycle contract.

Reproduce from a fresh checkout of the exact Rust pin with Bash and Rust 1.96.0. Run `bash /absolute/path/to/vpn-flow-/ghostlane-ui/native-candidates/compare-mtslink.sh` from that checkout. Locally the two candidate crate suites passed 169 tests (102 MTS Link, 67 VP8Channel including integration tests).

## UDP and ICE

The Android olcRTC branch starts with its own SOCKS port. hev selects UDP ASSOCIATE, and VP8Channel enables datagrams for MTS. The TUN installs an IPv4 default route and the mapped-IPv4 reply fix from V33. The client handles eligible DNS and direct rules first. For tunnelled UDP it seals a flow record, sends it on VP8Channel and looks up the reply by flow ID. The UDP wire encoder caps each inner payload at 1200 bytes. The sample aggregation limit is a separate constraint. The reference Go server at ae7455145c62294094c551569fae4165823b6ed2 authenticates the peer, resolves and checks the target, opens the UDP flow and seals its replies. A disabled server relay, oversized request/reply, missing pairing or unreachable destination can break this path. The installed VPS revision and its live UDP relay settings were not observed.

The MTS session negotiates VP9 with RTX and RTCP feedback, chooses ICE mode from its credentials and defaults to UDP. RTP writes are bounded ahead of str0m transmission. Cloudflare's browser ICE probe is an inner application transaction. Successful room ICE, SOCKS or HTTPS establishes different parts of the path. Only an observed STUN response for that transaction, or a controlled equivalent on the real device, can localize it further. Limits, target checks, MTS room, congestion settings and server configuration are preserved.

## Pixel 10 A/B without Android Studio

1. Save the key and routing settings. Capture V33 first. For each version use the same room, location, LTE signal, brightness, charge range and starting battery temperature. Run Wi-Fi as a separate series. Disconnect the charger.
2. Run 15 minutes connected with the screen off, then the same fixed-size upload/download. Record battery level and temperature before/after, elapsed time, loaded latency and any reconnect. Repeat each case three times, alternating versions when practical. With Android Platform Tools, `adb shell dumpsys battery` gives battery temperature in tenths of a degree C. Take readings at the endpoints. Thermal status and battery temperature measure different things.
3. For one matched pair capture a short System Tracing/Perfetto trace on the device. Inspect scheduled process CPU, wakes and available CPU/modem rails separately. Use `adb shell dumpsys meminfo org.proofkit.app.vpnflowtheme` at endpoints for PSS. The existing `tools/pixel10_profile.py` also records CPU, memory and thermal status. A trace is diagnostic and separate from the unplugged energy run.
4. While a transfer is active, switch Wi-Fi → LTE → Wi-Fi, then turn the screen off/on. Time a new HTTPS fetch from a tunneled app after each transition. Repeat the browser ICE test on the same endpoint; record timeout separately. Classify a manual disconnect separately from recovery.

The transport timer skips missed ticks. Both KCP planes share the Tokio task and mutex. The 2 ms readiness retry is conditional and bounded by one second per wait. Android releases the startup wake lock on success, the dashboard timer is lifecycle gated, and the service watchdog checks local SOCKS/TUN state and counters. A one-way TUN stall can trigger recovery; the local probe alone cannot verify Internet reachability. No new polling or JNI callbacks were added. There are no physical phone traces for this revision.

[Android system tracing](https://developer.android.com/topic/performance/tracing/on-device) · [Android dumpsys](https://developer.android.com/tools/dumpsys) · [Android Batterystats](https://developer.android.com/topic/performance/power/setup-battery-historian)
