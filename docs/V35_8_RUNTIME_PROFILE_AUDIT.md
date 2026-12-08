# V35.7 matrix and V35.8 experimental Android worker profile
V35.7 CI 47950579706 passed 25 existing runtime tests and 12 separate process loopback trials (4 concurrent clients, 256 roundtrips, 2 MiB aggregate payload, 0.5s empty idle after settling). Medians:
workers | busy ns | echo p95 us | elapsed us | park cycles
2 | 4407506 | 51 | 2565 | 320
3 | 5400944 | 49 | 2394 | 381
4 | 6000206 | 44 | 2250 | 416
6 | 5010666 | 87 | 3682 | 199
All reported idle busy ns and idle park deltas were zero. Busy duration is Tokio runtime accounting, not CPU energy or scheduler wake count. Loopback is short, synthetic and not the full tunnel. No physical Pixel benchmark yet.
V35.8 tests a two-worker Android-only profile (upstream clamp 2..6); does not pin threads to CPU cores or change blocking pool cap 4, stack 512KiB, or 10s blocking keepalive. Host/iOS defaults stay unchanged. This is a separate candidate, not a global recommendation. Tests include policy, actual configured shared runtime loopback workload, and inherited V35.6 RTC/transport regressions. Real MTS Link throughput, reconnect, thermal and idle power must be compared on the same handset against V35.6 before adopting. No production VPS, radio settings or keepalive changed.
Next: collect controlled power/scheduler traces using V35.6 protocol, actual ICE path, worker count from existing runtime memory_stats; use measured bottlenecks for further tuning. Avoid conflating Tokio parks with hardware wakeups.
