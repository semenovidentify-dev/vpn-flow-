# Shikari basic API audit
- Official documentation: https://shikari.do/api-access/docs
- FAQ: https://shikari.do/faq
- Export: Bearer token and active paid option, limit 1–1000, dates are publication timestamps, overlap 24h recommended. Filter is optional positive integer.
- Feed filters: GET /api/feed-filters; implemented in local dashboard. Test fixture is synthetic.
- Demo: GET /api/sr-demo, category array required, limit <=50. Live endpoint not verified from current environment. Demo is not production feed.
- No documented webhook or exact rate quota found in basic docs. Do not poll aggressively; verify allowed cadence first. Respect 429 and Retry-After.
- API introduces no extra delay beyond Shikari ingestion, FAQ estimates 3–8 minutes typically, docs allow hours. Measure source-to-discovery and discovery-to-local separately.
- Example export schema does not guarantee user_link; require explicit destination and retain manual review, no inferred identities.
- Next: timestamp collision pagination, durable per-filter cursors, local token storage in Keychain, permitted Telegram notifications, real subscription integration tests, indexed storage. No credentials or personal data in public repository.
