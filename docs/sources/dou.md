# DOU (jobs.dou.ua, Ukraine)

Researched 2026-12-04. About 10 requests in total, 2 to 3 s apart, `User-Agent: LeadRadarResearch/0.1`.

## 1. Official access

- DOU publishes public RSS 2.0 feeds. There is no API, partner programme or data export, and no documented
  feed usage rules (nothing on the site, nothing in a search).
- Endpoint: `GET https://jobs.dou.ua/vacancies/feeds/` with the same filters as the site search. Auth: none. Cost: free.
- Params (verified):
  - `category=<name>`: exact value from the site's category dropdown (see section 6). Verified for `Support`,
    `Assistant`, `Office Manager`, `SysAdmin`.
  - `city=<name>`: Ukrainian spelling, URL-encoded, e.g. `city=%D0%9A%D0%B8%D1%97%D0%B2` (Kyiv). Verified. The
    remote/abroad values were not enumerated.
  - Not verified, probably supported as on the site search: `exp`, `remote`, `relocation`.
  - `page` is ignored: `?category=Assistant&page=2` returned the same items as page 1.
- Pagination and limits: none. No-filter feed returns the 50 newest postings, a category feed the 25 newest (17 for
  Office Manager + Kyiv). The window is days to weeks depending on category volume (Assistant: 13 days, Support: 2 days).
  So history cannot be backfilled; poll every category regularly and dedupe by vacancy id.
- Response headers: `cache-control: max-age=600`, `last-modified` set. Content refreshes about every 10 minutes
  (Cloudflare in front). Conditional requests (`If-Modified-Since`) should be used.

## 2. robots.txt

`https://jobs.dou.ua/robots.txt` (200). The `User-agent: *` block disallows only:

```
Disallow: /ajax-impressions-track/
Disallow: /ajax-login/
Disallow: /comment-action/
```

(plus password reset and comment endpoints). `/vacancies/feeds/` and `/vacancies/` are allowed for generic agents.
Named bots (Slurp, MJ12bot, BLEXBot, Exabot, ...) are blocked entirely; a custom UA is not among them. Yandex alone
is disallowed `/vacancies/*search=*`. No `Crawl-delay`.

## 3. Terms of use

Governing document: [Правила користування вебсайтом](https://dou.ua/legal/) (version 01, 30 Jan 2011), linked from
the jobs.dou.ua footer. There is no separate jobs or RSS licence.

- Clause 2.5 obliges the user to access the site only through the user interface, and not to use automated
  software, including for automatically collecting information published on the site, without the consent of the
  Administration.
- Clause 3.2 grants a licence for non-commercial use only (Creative Commons BY-NC-SA) of works published on the site.
  This is aimed at user-contributed content; job postings are written by employers, so their reuse rights are
  unclear, but nothing grants commercial reuse.
- The terms do not mention RSS. The feed is a deliberate machine-readable interface that DOU links from the
  vacancy pages (it is intended for feed readers), but that is not the same as written consent for a commercial
  pipeline, and the terms say consent must come from the Administration.

Verdict on commercial lead generation: not explicitly permitted. Automated collection needs DOU's consent, and
commercial reuse is not licensed. Contact details are on [dou.ua/contacts](https://dou.ua/contacts/). Privacy
policy: [dou.ua/privacy](https://dou.ua/privacy/). This is a reading of the text, not legal advice.

## 4. Rate limits

Nothing documented. Use a conservative default: at most 1 request / 2 s, sequential, one pass of about 15 to 25
requests (one per category, optionally per city) at most every 30 to 60 minutes, honour `Last-Modified`/`max-age=600`,
back off on 429/5xx. Identified `User-Agent` with a project name and a contact URL (no personal details).
Feed XML is 100 to 320 KB per request because descriptions are full postings.

## 5. Data shape

Each `<item>` has exactly: `title`, `link`, `description`, `pubDate`, `guid`. No `category`, `author`, enclosure or
structured fields. Fixtures (hand-anonymized, fictitious companies):
`api/tests/fixtures/dou/feed_assistant.xml`, `api/tests/fixtures/dou/feed_office_manager_kyiv.xml`.

| Need | Source | Notes |
|---|---|---|
| Title + company + location + salary | `title` | Pattern `"<position> в <company>[, <salary>][, <city>][, віддалено]"`. Split on the last `" в "` before the comma list; company names can contain commas and the word "в" only rarely. Salary looks like `$1000–1500` or `до&nbsp;$1000` (HTML-escaped). City is a Ukrainian name or `Варшава (Польща)`; `віддалено` means remote. Fragile, parse defensively. |
| Company id | `link` path `/companies/<slug>/vacancies/<id>/` | The slug is a stable company identifier; use it as the dedup key and as a lookup for `https://jobs.dou.ua/companies/<slug>/` (company page with website link, not fetched here). |
| Vacancy id | `link` path number | Stable integer. `guid` ends in a changing timestamp (`?1796415473`), so do not use it for dedup. |
| URL | `link` | Strip `?utm_source=jobsrss`. |
| Date | `pubDate` | RFC 822 with +0200 offset (Kyiv time); equals publish or last-bump time, not necessarily first posting. |
| Description | `description` | HTML-escaped HTML (full posting body). |
| Category | feed title only | Not per item. Record the category you requested yourself. |

Personal data to drop:
- Recruiter names, emails and phones can appear inside `description` (contact line at the end of a posting). In the
  live pulls (about 100 postings) I found no email and one phone-like number, but it is allowed free text. The
  connector should strip the HTML and not store the body at all unless needed; if it does, redact emails, phone
  numbers and "contact: <name>" lines before storage. The fixture `900001` contains a fake email on purpose to test
  this.
- The feed carries no recruiter name field and no apply links.

## 6. Signal fit

Categories on the site (60): `.NET, Account Manager, AI/ML, Analyst, Android, Animator, Architect, Artist,
Assistant, Big Data, Blockchain, C++, C-level, Copywriter, Data Engineer, Data Science, DBA, Design, DevOps,
Embedded, Engineering Manager, Erlang, ERP/CRM, Event Manager, Finance, Flutter, Front End, Golang, Hardware, HR,
iOS/macOS, Java, Legal, Logistics, Marketing, No-code, Node.js, Office Manager, Other, PHP, Procurement, Product
Manager, Project Manager, Python, QA, React Native, Ruby, Rust, Sales, Salesforce, SAP, Scala, Scrum Master,
Security, SEO, Support, SysAdmin, Technical Writer, Unity, Unreal Engine, Військова справа`.

Fit for routine, automatable roles: moderate to low. DOU is an IT-focused board, so volume of operators and data
entry is small. Useful categories:
- Strong: `Assistant`, `Office Manager`, `Support`, `Logistics`, `Procurement`, `Finance`, `Legal`, `HR`.
- Medium: `Account Manager`, `Sales`, `Event Manager`, `Copywriter`, `SEO`, `Marketing`, `Technical Writer`
  (content ops), `ERP/CRM`, `SAP`, `Salesforce`, `No-code` (companies already buying process tooling).
- Skip: all engineering categories, `Design`, `C-level`, `Військова справа`.
- Observed noise in `Support`: software support engineers and developer roles that mention "support". Filter by
  title keywords (operator, data entry, order, document, administrator, assistant, support specialist) and
  exclude engineering words.
- Value: the company slug links to employer pages in a tech market, so the leads are IT/product companies and
  Ukrainian businesses with offices. Good for "operations and back office at a tech company", weak for traditional
  mass-operator employers (those are work.ua/robota.ua).

## Recommendation

**Do not use (until DOU gives written consent).** The RSS feed is technically open and robots.txt allows it, but
the terms forbid automated collection without the Administration's consent and license reuse only for
non-commercial purposes; commercial lead generation is not covered. If consent is obtained, switch to
**use with limits** with this approach:

- One module polls `/vacancies/feeds/` per selected category (about 12 of the strong and medium list), at most
  1 request / 2 s, every 30 to 60 minutes, with `If-Modified-Since` and a project `User-Agent`; dedup by vacancy
  id, aggregate by company slug.
- Parse company, city and salary from `title` defensively, keep the raw title; strip HTML from `description` and
  redact emails/phones/names before storing, keeping only company-level data.
- Fixture tests against the two XML files above, no live network. Ask for consent first by writing to the DOU
  contacts address and record the answer in this file and in an ADR.
