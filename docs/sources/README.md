# Sources

Every source is checked before a connector is written: official API or feed, robots.txt, terms of use,
rate limits and data shape. One file per source, `docs/sources/<source>.md`, ends with a recommendation.

| Source | Country | Access | Status |
|---|---|---|---|
| DOU | UA | Public RSS, no key | researched: [do not use until DOU consents](dou.md) (ToS forbid automated collection, non-commercial licence) |
| work.ua | UA | None (no API/feed; Cloudflare challenge on listings) | rejected: do not use ([notes](work-ua.md)) |
| robota.ua | UA | none official; site blocks bots (Cloudflare) | do not use: terms and robots.txt unverifiable, ask for permission |
| JobTech JobSearch/JobStream (Arbetsförmedlingen) | SE | Official open API, no key needed in practice | researched: use ([jobtech.md](jobtech.md)); confirm licence text before launch |
| Adzuna | PL, DE | Official API | rejected: ToS forbid lead generation ([ADR 0004](../adr/0004-drop-adzuna-use-jobtech.md)) |

Rules for all connectors: company-level data only, no personal data of employees or recruiters,
polite rate limits, identified `User-Agent`, fixture-based tests without live network.
