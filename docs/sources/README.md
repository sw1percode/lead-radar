# Sources

Every source is checked before a connector is written: official API or feed, robots.txt, terms of use,
rate limits and data shape. One file per source, `docs/sources/<source>.md`, ends with a recommendation.

| Source | Country | Access | Status |
|---|---|---|---|
| DOU | UA | RSS | to research |
| work.ua | UA | to research | to research |
| robota.ua | UA | to research | to research |
| Adzuna | PL, DE | Official API (free key) | to research |
| JobTech (Arbetsförmedlingen) | SE | Official open API | to research |

Rules for all connectors: company-level data only, no personal data of employees or recruiters,
polite rate limits, identified `User-Agent`, fixture-based tests without live network.
