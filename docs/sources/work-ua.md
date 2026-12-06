# work.ua (Ukraine)

Researched 2026-12-04. Network use: robots.txt, the public terms page, one request each to the home page and one
listing page (both answered with a Cloudflare challenge, see below).

## Official access

- No public API, RSS/Atom feed, XML export or partner/data programme found. The site footer, the About pages
  (`/about-us/`) and web search show none. Third-party sources (a WordPress plugin FAQ, Apify actors) say
  work.ua has no API and that all data is scraped.
- Integrations that exist (for example a paid Odoo module) work through an employer account for posting
  vacancies. That is the opposite direction: it publishes the customer's own vacancies, it does not export
  the market.
- The only route to official access would be to ask work.ua commercially for a data licence. Nothing is
  published about auth, quotas or pricing.

## robots.txt

`https://www.work.ua/robots.txt` allows `User-agent: *` on public vacancy pages and only blocks account areas,
print views, API poll endpoints and many filter query strings. Rules relevant to listings:

```
Disallow: /*/?*salaryfrom=      (also employment=, days=, sort=, experience=, period=, regionId=, ...)
Disallow: /jobs-*-/
Allow:    /*/?*student=
User-agent: ClaudeBot
Crawl-delay: 2
```

So plain listing and vacancy URLs are not blocked, but the useful filters (period, sort, salary, region id)
are. Without `days`/`period`/`sort`, "new since last run" cannot be requested; it would need full pagination.
Only ClaudeBot has a stated crawl delay; the generic section has none.

## Terms of use

Page: <https://www.work.ua/about-us/conditions/> (Ukrainian; "Rules and conditions of using the service",
an agreement between Work Ukraine LLC and the user).

- The terms contain no explicit clause on scraping, bots or automated access, and none on reuse of listings
  for marketing or sales. Section 1 lists user duties (no fake data, no spam under the guise of vacancies,
  1.10; no collecting personal data of other users, 1.13). Clause 1.13 is about posting such data, but it
  shows the intent to protect user data.
- Clause 3.8 lets the company reuse employer-published materials, for example on partner sites. It does not
  grant that right to third parties, so reuse by others is not licensed.
- Clause 1.20 requires using the service per the agreement and applicable law.
- Silence is not permission. Listings are the company's database, and the agreement applies to anyone using
  the service. This should be confirmed with a lawyer or in writing with work.ua. I am not giving legal advice.

## Technical access

Both the home page and a listing page (`/jobs-kyiv-data+entry/`) returned HTTP 403 with a Cloudflare
"verify your connection" challenge (JavaScript and cookies required) to an identified non-browser client, even
though robots.txt does not disallow the path. Passing it would need a headless browser solving the challenge,
or a spoofed User-Agent. That is circumventing an access control and is not done here. Because of this, no
fixture was saved and the data shape below is unverified.

## Rate limits

None documented. If access were ever granted: 1 request / 2 s, honouring the ClaudeBot-style delay as a floor.

## Data shape (not verified, from public page knowledge)

Typical vacancy page: title, company name and link (`/jobs/by-company/<id>/`), city, salary text (often
absent), publication date, description in HTML, vacancy id in the URL (`/jobs/<id>/`). A company can be
identified by the numeric company id; "anonymous publication" (clause 1.14) hides the name. Contact phones on
the page are behind a click (`phone-click` is disallowed in robots.txt) and are personal data we must not collect.

## Signal fit

High in principle: work.ua is the largest general job board in Ukraine, with many operator, admin and
data-entry roles. Filtering would be by title keywords and category, since the useful query filters are
disallowed in robots.txt. Moot unless access is granted.

## Recommendation

**do not use** (no official API or feed, an active Cloudflare bot challenge on listing pages, and the terms
neither permit nor clearly allow commercial automated collection).

- Do not write a connector now. Cover Ukraine through DOU RSS and robota.ua (research them separately) first.
- Optional: ask work.ua in writing for a data licence or feed; if they grant one, reopen this file and use the
  feed with the limits above.
- Do not use third-party scrapers (Apify and similar) as a workaround: they carry the same terms and
  access-control issues and add a data-processor dependency.
