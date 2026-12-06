# JobTech (Arbetsförmedlingen, Sweden)

Researched 2026-12-04. Official open job-ad APIs of the Swedish Public Employment Service (Platsbanken data),
run by JobTech Dev. Three services share one ad model: **JobSearch** (query), **JobStream** (changes and
snapshot), **Historical** (expired ads, not needed here).

- JobSearch: `https://jobsearch.api.jobtechdev.se` (Swagger at `/`, spec at `/swagger.json`, v1.37.0)
- JobStream: `https://jobstream.api.jobtechdev.se` (spec at `/swagger.json`, v2.1.1)
- Taxonomy (concept ids): `https://taxonomy.api.jobtechdev.se/v1/taxonomy/main/concepts`

## 1. Official access

Public, official, free. The docs ([JobSearch](https://gitlab.com/arbetsformedlingen/job-ads/jobsearch-apis/-/blob/main/docs/GettingStartedJobSearchEN.md),
[JobStream](https://gitlab.com/arbetsformedlingen/job-ads/jobsearch-apis/-/blob/main/docs/GettingStartedJobStreamEN.md))
still say "you need a key", and CORS allows an `api-key` header. In practice, on 2026-12-04, `/search`,
`/v2/stream` and the taxonomy API all answered `200` with no key and no header. A 2022
[JobTech news post](https://jobtechdev.se/en/news/vi-slutar-anvaenda-api-nycklar) said per-user keys were
dropped for most APIs and JobSearch/JobStream moved to one shared general key; that no longer seems enforced.
Treat "no key" as the current behaviour, but make an optional `JOBTECH_API_KEY` setting that adds the `api-key`
header if it is ever required again. No pricing, no quota tiers.

## 2. robots.txt

`/robots.txt` returns `404` on `jobsearch.api.jobtechdev.se`, `jobstream.api.jobtechdev.se`,
`taxonomy.api.jobtechdev.se` and `data.jobtechdev.se`: no restrictions are published. Irrelevant in practice,
since these are documented machine APIs, not HTML pages. Platsbanken HTML must not be scraped; use the API.

## 3. Terms of use

- Licence: JobTech ad data is widely described as CC0 (public domain). I could not confirm this on an
  official page: the Arbetsförmedlingen
  [open data page](https://arbetsformedlingen.se/other-languages/english-engelska/about-the-website/apis-and-open-data)
  names no licence, and the [data portal](https://data.arbetsformedlingen.se/) defines open data as free to use and share
  "regardless of purpose" and does not mention CC0. The repository code is Apache 2.0. **Before launch, confirm the
  licence on the dataset page in the Arbetsförmedlingen data catalogue** or by email to JobTech support.
- Commercial use and lead generation: nothing found that restricts them. The Platsbanken
  [advertising conditions](https://arbetsformedlingen.se/for-arbetsgivare/rekrytera/annonsera-i-platsbanken/for-over-annonser-till-platsbanken/connect-your-recruitment-tool-to-platsbanken/advertising-conditions)
  govern employers who post ads and list who may retrieve them, including users of the open interface. This is the
  opposite of Adzuna, whose ToS forbid lead generation (ADR 0004).
- Personal data: the licence covers the ad text, not GDPR. Ads contain named contact persons; employers must have
  consent to publish them, but our reuse is separate. We drop them (section 6).
- The docs say JobSearch is not meant for bulk collection of all ads (bandwidth, no completeness guarantee) and
  point to JobStream for that.

## 4. Rate limits

- JobStream `/stream`: documented limit of one request per minute. `/snapshot`: no limit stated.
- JobSearch: no number documented; `429` means too many requests. No `RateLimit` or `Retry-After` headers seen.
- Default for the connector: at most 1 request / 2 s on JobSearch, 1 request / 60 s on `/stream`, treat `429`
  as a signal to back off (exponential, honour `Retry-After` if present), identified `User-Agent`.

## 5. Endpoints

### JobSearch `GET /search`

| Param | Notes |
|---|---|
| `q` | Free text over headline, description, employer name. Smart free text is on by default; `x-feature-disable-smart-freetext: true` makes it plain. |
| `occupation-field`, `occupation-group`, `occupation-name` | Repeatable, taxonomy concept ids (`kLyY_rwr_aJr`, not SSYK codes). |
| `published-after`, `published-before` | `YYYY-mm-ddTHH:MM:SS`; `published-after` also takes minutes (e.g. `60`). |
| `municipality`, `region`, `country`, `employer` | Concept ids; `employer` takes a name or organisation number (digits only). |
| `offset` | 0 to 2000. |
| `limit` | 0 to 100 (default 10). `limit=0` with `stats=` gives counts only. |
| `sort` | `relevance` (default), `pubdate-desc`, `pubdate-asc`. |
| `stats`, `stats.limit` | Counts per `occupation-field`, `occupation-group`, `municipality`, ... (limit up to 30). |
| `resdet` | `full` (default) or `brief`. |

Hard cap: `offset` + `limit` reaches about 2,100 hits per query, so a search must be split (by group or date
window) to page through more. Verified: `published-after=2026-12-01T00:00:00` with five routine groups returned
247 hits. `GET /ad/{id}` returns one ad.

### JobStream

- `GET /v2/snapshot`: all currently open ads, about 300 MB, no parameters. `GET /v2/stream`: changes since
  `updated-after` (optional `updated-before`), filters `occupation-concept-id` and `location-concept-id`
  (OR within a filter, AND across). v1 `/stream`, `/snapshot` and `/feed` (`date`, `updated-before-date`) still exist; use v2.
  `/v2/snapshot` answers `405` to `HEAD`, so size was not measured directly.
- Stream returns a JSON array of new or changed ads (same shape as search) plus removal events
  `{"id", "removed": true, "removed_date", occupation/group/field/municipality/region/country concept ids}`,
  kept for 90 days. An ad is "updated" if its id is already known.
- Observed: one request with `updated-after` ~1 hour back and no filter returned 37 events (8 removals), ~285 KB
  for a single group filter. The stream is the unfiltered feed of everything that changed.

### Which fits a daily incremental fetch

**`/v2/stream` with `updated-after` = last successful run, filtered by `occupation-concept-id`** (the routine
groups below). It is the documented path for incremental collection, returns each changed ad once, gives
removal events (useful to expire signals), and one call per day is far below the 1/min limit. Take one
`/v2/snapshot` only for the initial backfill (or use filtered `/stream` with an old `updated-after`), not daily.
JobSearch is the fallback for ad-hoc queries (`q`, per-group `published-after`, `sort=pubdate-desc`). Keep a
small overlap (for example 1 hour) and dedupe on `id`, since `updated-after` is "changed", not "published".

## 6. Data shape

Fields per ad (full list: [AdFields](https://gitlab.com/arbetsformedlingen/job-ads/jobsearch/jobsearch-api/-/blob/main/docs/AdFields.md)):

| Need | Field |
|---|---|
| Source id | `id` (string, stable per ad) |
| Title | `headline` |
| Company name | `employer.name` (`employer.workplace` can be a unit) |
| Company identity | `employer.organization_number` (10 digits, no dash) |
| Location | `workplace_address.municipality`, `.municipality_code`, `.region`, `.country`; also `workplace_addresses[]` |
| Dates | `publication_date`, `application_deadline`, `last_publication_date`, `removed_date` |
| URL | `webpage_url` (Platsbanken ad page) |
| Description | `description.text` (plain), `description.text_formatted` (HTML) |
| Classification | `occupation`, `occupation_group`, `occupation_field` (each `concept_id`, `label`, `legacy_ams_taxonomy_id` = SSYK) |
| Other | `number_of_vacancies`, `employment_type`, `working_hours_type`, `salary_type`, `salary_description` (free text, often empty), `must_have.skills`, `source_type`, `timestamp` |

**Identifying the company.** Use `employer.organization_number` (Swedish orgnr) as the primary key; normalise
to digits. Fall back to a normalised `employer.name` when it is missing. It is absent for sole traders
("enskild firma", where it would equal a personal identity number), and `employer.name` may then be a person's
trade name: treat such records as low confidence and do not store them as company leads. Staffing firms
(Adecco, StudentConsulting, Snabb Jobb) appear as employer for client roles; flag them (rule list or
`employer.name` pattern) because the real buyer is hidden. Salary is rarely structured.

**Fields the connector must drop (personal or contact data):**

- `application_contacts[]` (`name`, `email`, `telephone`, `description`, `contact_type`): named individuals.
  Confirmed in live data with real names, emails and direct phone numbers.
- `employer.email`, `employer.phone_number`, `application_details.email`: may be personal; not needed.
- `application_details.url` and `information`, `other`, `reference`: can carry per-application tokens or names.
  Keep at most the host if useful.
- `description.*` free text can contain a recruiter name or email: do not store the full text unfiltered. Keep it
  for classification in memory, scrub emails and phone numbers before persisting, or persist only a short
  excerpt. `logo_url` is not needed.
- `employer.url` is a public corporate website and is fine to keep (useful for enrichment).

Apply the drop at parse time with an explicit allowlist of kept fields, not a denylist.

**Fixtures** (`api/tests/fixtures/jobtech/`, contacts replaced by `Test Person`, `contact@example.com`,
`+46000000000`; descriptions truncated; application URLs stripped of query tokens):

- `search_routine_roles.json`: `/search` response, two hits, with the `application_contacts` shape.
- `stream_changes.json`: `/v2/stream` array, two ads and one removal event.

## 7. Signal fit

Sweden is a strong fit: Platsbanken is the national job board and all employers with public-sector, staffing and
many private ads post there, with structured taxonomy classification, so routine roles can be filtered without
text guessing. Coverage is weaker for small companies that only use their own site or LinkedIn.

Routine-role filter, by `occupation-group` concept id (SSYK 2012 in parentheses; ids seen live 2026-12-04):

| Concept id | Group |
|---|---|
| `L7eh_ihX_vM5` | Löne- och personaladministratörer (4112) |
| `ij8k_EwC_zyB` | Ekonomiassistenter m.fl. (4111) |
| `eQ4M_CNm_ozj` | Övriga kontorsassistenter och sekreterare (4119) |
| `2kLc_pto_DpV` | Medicinska sekreterare, vårdadministratörer (4117) |
| `iWcY_mko_rq2` | Inköps- och orderassistenter (4115) |
| `8A1f_sxQ_adT` | Ordersamordnare m.fl. (3324) |
| `p16X_44f_rwZ` | Marknads- och försäljningsassistenter (4114) |
| `pwRH_MT1_8nR` | Kundtjänstpersonal (4222) |
| `ByrL_ANp_UwV` | Kontorsreceptionister (4225) |
| `kLyY_rwr_aJr` | Lager- och terminalpersonal (4322) |
| `gaBh_1vR_tNE` | Brevbärare och postterminalarbetare (4420) |

Fields: `X82t_awd_Qyc` (Administration, ekonomi, juridik) is the best single field but also holds analysts and
lawyers, so prefer groups. Data entry, bookkeeping and document-handling groups (SSYK 41xx, 44xx) were not all
present in the live counts; resolve ids from the taxonomy API (`type=occupation-group`, `include-legacy-information=true`)
at build time rather than hard-coding, and keep the list in the agency profile YAML. Add a keyword pass on
`headline` (e.g. `dataregistrering`, `orderhantering`, `fakturering`, `kundtjänst`, `administratör`, `koordinator`)
for roles classified elsewhere. Volume check: field Administration has about 3,850 open ads and customer service
alone about 370, so a day's delta is tens to low hundreds of ads.

## Recommendation

**use (official API/feed).** Official, free, no key needed today, structured taxonomy and orgnr, no published
restrictions. One open item: confirm the CC0/licence statement on the official dataset page before launch.

Connector approach:

- Call `GET /v2/stream?updated-after=<last_run - 1h>&occupation-concept-id=<groups>` once per run (>= 60 s
  between calls, identified `User-Agent`, optional `api-key` header from settings); one `/v2/snapshot` only for
  backfill. Dedupe on `id`; handle `removed: true` events by closing the signal.
- Parse with an allowlist: `id`, `headline`, `employer.name`, `employer.organization_number`, `employer.url`,
  `workplace_address.municipality`/`region`, `publication_date`, `application_deadline`, `webpage_url`, occupation
  concepts, scrubbed description. Never store `application_contacts` or any email or phone.
- Key companies by orgnr; mark staffing agencies and sole traders. Tests use the two fixtures with no live network.
