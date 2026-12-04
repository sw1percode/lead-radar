# 4. Drop Adzuna, use JobTech JobSearch as the EU source

Date: 2026-12-04 · Status: accepted

## Context
The plan had Adzuna's API as the source for Poland and Germany. Its terms forbid using the data for sales
prospecting and lead generation without a written licence, and producing sales leads is exactly what Lead
Radar does. We still want one EU source next to the Ukrainian ones.

## Decision
Adzuna is removed: no connector, no `ADZUNA_*` settings. The EU source is the JobTech JobSearch API of the
Swedish Public Employment Service (Arbetsförmedlingen): open data under CC0, no API key. Every new source
must have terms that allow commercial lead generation; `source-researcher` checks this before any code.

## Alternatives
- **Keep Adzuna and ask for a licence.** Uncertain and slow, and the project would depend on someone else's
  approval.
- **Scrape Polish or German job boards.** Their terms and robots rules are no clearer, and scraping is
  harder to defend than an open API.

## Consequences
- No API key to manage for the EU source.
- Poland and Germany have no source for now, although the first agency profile targets Poland. A Polish
  source needs its own research and ADR.
- JobTech postings are mostly in Swedish, so the routine-role rules and LLM prompts must handle Swedish.
