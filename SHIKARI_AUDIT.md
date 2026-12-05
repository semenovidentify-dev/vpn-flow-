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

## Recheck 2026-12-05
Official basic API docs confirm export, feed-filters and sr-demo only; sresult/{id} and sresults are listed under extended API with separate access. Basic export example does not guarantee a contact URL. Date is source publication time, not discovery time. Server returns up to 1000 records and suggests overlap. Updated parser rejects oversized and trailing-data responses; cursor uses parsed timestamps, stops on non-decreasing time or invalid page order. Equal-timestamp saturation still requires provider cursor or smaller partition strategy, not solved by subtracting time. Concurrent manual Shikari requests now rejected locally; vendor quota and webhooks remain unverified. No live paid request made.

2026-12-05: FAQ Q18 confirms paid API add-on, personal token beside subscription after payment, no API on free/trial. Target category IDs unverified; paid export does not require them. Public demo documented ID 27 is photo/video, not target. Public web request unavailable, CI diagnostic added. Demo schema lacks message_link. No real Telegram authorization without user consent and credentials.

Alternative: official per-tab RSS and Telegram notifications, FAQ Q4. Paid API option also unlocks direct links in RSS and mail; preserve links as supplied. Basic API simultaneous with website; RSS and Telegram delivery SLA not documented. FAQ Q11 estimates 3–8 min ingestion; no claim that RSS or notifications are equivalent. Public ordering page calculator does not expose exact surcharge in retrieved text. Need compare timestamps on actual feed before selecting source or polling interval. Manual RSS import implemented with synthetic tests; no live subscription yet.

CI #6 public endpoint verified, live category 27 = Стиль и красота, not photo/video; target IDs still unverified. Measure request and import duration separately from source publication age; only real same-post comparisons can estimate relative RSS/API/Telegram delivery. Demo responses cannot establish ingestion lag. Telegram native update mechanisms documented at https://core.telegram.org/api/updates and https://core.telegram.org/bots/api; require permitted access, bot cannot automatically read unrelated chats. Do not infer a delivery guarantee.
