# Manager 1.3.21 — AmneziaWG

Upgrade from exact verified Manager 1.3.20 (commit e504e8607cd9f5887dd64c838265c44ab90722f5).
The existing localhost-only authenticated panel, four original tabs, RTC services, settings, billing and keys are preserved. Fifth tab AmneziaWG. No public remote panel, no SSH credentials or VPN keys are sent to an external service.

- Read-only live state, peer count, last handshake, installed tools version and official stable tools release check.
- Import one existing working AWG .conf on the authenticated panel. The source client's private key and PSK are not saved. Its public key, client-only parameters and peer settings are checked against the live server and recorded without exposing them.
- Create individual profiles, copy or download .conf, generate local PNG QR with pinned offline wheels, revoke managed and supported old peers with explicit confirmation. The initial template peer is protected; existing private keys cannot be reconstructed. QR native config roundtrips exactly; scanning through real apps still must be verified.
- Docker amnezia-awg2, interface awg0, file /opt/amnezia/awg/awg0.conf. Exact live/persistent peer agreement required; unsupported layouts, an unfinished transaction or ambiguous source settings block changes. IPv4 server allocation, no overlapping addresses.
- Only a single selected peer is modified through AWG utilities; no broad syncconf, no restart. Compare file SHA before committing, preserve unrelated peers and store recovery journal if rollback cannot be proved. The official Amnezia clientsTable is not altered; use one management interface after migration. Keep the existing app until a new trial configuration has actually connected to your VPS.
- Installer is a pinned two-step download/verification with rollback to Manager files only. It aborts if installed Manager source differs, AWG is absent or health cannot be proved.
- Official tools release check is information only: container/kernel upgrades need separate compatibility testing and owner consent to avoid invalidating keys.
- Local tests exercise fake server data and real isolated shell transaction; real Chromium tests at 320x700, 390x844 and 1280x900. No access to live VPS, actual Pixel handshake/restart persistence unverified.
