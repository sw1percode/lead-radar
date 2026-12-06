# robota.ua (UA)

Researched 2026-12-04. Verdict: **do not use** without written permission. Terms and robots.txt could not be
read, and the site actively blocks automated clients.

## 1. Official access

- No documented public API, partner programme, RSS/Atom feed or data export was found. Searches return no
  developer portal, only third-party scrapers (Apify actors) and a WordPress plugin.
- `api.robota.ua` exists as the backend of the site and mobile apps. The WordPress plugin
  [Vacancy Scraper UA](https://wordpress.org/plugins/vacancy-scraper-ua/) says it calls
  `api.robota.ua/companies/{id}/published-vacancies` and `/dictionary/city` without a key. This is an
  undocumented internal API, not an offer to third parties. Unverified by us, and it can change at any time.
- Employer-side integrations (posting vacancies, candidate base) are sold products for paying employers;
  nothing indicates read access to listings for third parties.
- Auth, keys, quotas, pricing: none published.

## 2. robots.txt

Not readable. `https://robota.ua/robots.txt` returns HTTP 403 with a Cloudflare "Just a moment..." challenge
to plain HTTP clients (curl with an identified User-Agent and WebFetch both tried, once each). We did not try
to solve the challenge or use a headless browser: a bot challenge on every path, including robots.txt, is an
explicit signal that automated access is not welcome. Without the file we cannot show that listing paths are allowed.

## 3. Terms of use

Not verified. All candidate pages (`/ua/terms`, `/ua/agreement`, `/ua/terms-of-use`, `about.robota.ua`,
`api.robota.ua`) returned 403 to automated clients, and search did not surface the text. The site footer
links to "Умови користування", a public offer and a code of conduct, but we have no clause on automated access,
scraping or reuse of listings to cite. No section numbers or quotes are given, to avoid inventing any.
Manual follow-up: a person opens the terms in a normal browser and records the relevant clauses here.

Related evidence: the company publicly describes automatic algorithms that detect and block suspicious
activity ([budni.robota.ua](https://budni.robota.ua/news/novi-nalashtuvannya-pryvatnosti)). That describes
their defences, not a licence.

## 4. Rate limits

None documented. If permission were ever granted: 1 request / 2 s, identified User-Agent, honour any
limits given in writing.

## 5. Data shape

Not sampled. No fixture saved: the recommendation is not "use", and a sample could only come from the
challenge-protected site or the undocumented API. From third-party descriptions, a posting would have
title, company name and id, city, salary range, publication date, URL and description; the company id from
`published-vacancies` would be the stable company key. All unverified.

## 6. Signal fit

Strong in principle: robota.ua is one of the two largest UA job boards (with work.ua) and has many operator,
data-entry, order-processing and admin roles. Filtering would use rubric/title keywords and company id. The
fit is moot while access is not permitted. DOU RSS and work.ua cover similar ground for UA.

## Recommendation

**do not use (access not verified, bot-protected, no official API)**

- Not allowed to assume permission: terms and robots.txt are unreadable, the site returns a bot challenge, and
  the only API is undocumented. Evading the challenge or using the internal API would be scraping against
  signals of refusal, in a public repo built for a commercial lead-gen purpose.
- Reopen if: (a) a person reads the terms in a browser and they permit it, or (b) robota.ua gives written
  permission or a partner feed. Email their partnerships/support contact to ask for a vacancy feed.
- If reopened: one connector module, official feed or permitted endpoint only, 1 request / 2 s, company id
  as key, fixture-based tests. Until then rely on DOU RSS and JobTech.
