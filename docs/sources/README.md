# Sources

Every source is checked before a connector is written: official API or feed, robots.txt, terms of use,
rate limits and data shape. One file per source, `docs/sources/<source>.md`, ends with a recommendation.

| Source | Country | Access | Status |
|---|---|---|---|
| DOU | UA | RSS | to research |
| work.ua | UA | to research | to research |
| robota.ua | UA | to research | to research |
| JobTech JobSearch (Arbetsförmedlingen) | SE | Official open API, CC0, no key | to research |
| Adzuna | PL, DE | Official API | rejected: ToS forbid lead generation ([ADR 0004](../adr/0004-drop-adzuna-use-jobtech.md)) |

Rules for all connectors: company-level data only, no personal data of employees or recruiters,
polite rate limits, identified `User-Agent`, fixture-based tests without live network.
