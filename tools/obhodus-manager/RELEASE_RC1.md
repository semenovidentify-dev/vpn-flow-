# Obhodus Manager 1.0 RC1

## Scope

- Manager-only deployment on the existing VPS; no changes to nginx, TLS, olcRTC, configuration, or user keys.
- Local VPN and interface traffic history, foreground live telemetry, optional per-key sessions.
- Authenticated web manifest and icons. No service worker, offline credential cache, or third-party assets. Browser installation and client certificate selection must be tested on physical devices; use an ordinary browser tab if standalone mode cannot select the certificate.
- Core activation is a separate root-only operation. No automatic upstream installation or browser-triggered binary replacement.

## Release acceptance

1. CI syntax, HTTP authentication tests, and all Python regression tests pass.
2. Deploy only the reviewed manager release via deploy_manager.sh; verify authenticated health checks. Preserve the printed backup path.
3. On the existing production core, verify stats, history after two samples, access creation and revocation using a disposable test profile, and unchanged owner access.
4. Verify Pixel Chrome, iPad Safari and desktop browser over the existing mTLS configuration, including manifest, install/shortcut, certificate selection and foreground refresh.
5. On an isolated test VPS, exercise the root-only core staging/activation path, actual persistent systemd rollback, restart/reboot, manual confirmation, and failure cases. Keep SSH available outside the VPN.
6. Only after that, test the reviewed online-capable candidate against the current core on equivalent network conditions. Compare throughput, latency, CPU, and real VPN reconnect/revocation. Do not deploy if a reproducible regression appears.
7. Promote to stable only when the relevant gates have passed. Old core reports unknown online status, not zero.

## Limitations

History starts when sampling starts. Gaps and resets can undercount actual usage; the network interface counters are not provider billing data. Session counts reflect server-known live sessions and can lag physical disconnect until liveness detection. No exact last-seen or per-session duration is exposed yet.

The upgrade helper is not a general package manager. Its candidate requires independent review and a pinned source reference and hash. Core trial does not restore configuration or user keys, and manual confirmation is required after real traffic testing.
