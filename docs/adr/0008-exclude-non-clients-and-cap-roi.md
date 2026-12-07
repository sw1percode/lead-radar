# 8. Exclude non-clients and cap the ROI estimate

Date: 2026-12-07 · Status: accepted

## Context
The first real run put contact-centre and BPO companies at the top: Releasy Customer Management (about
$65k a month for 3 ads), Transcom ($26k for 2) and Foundever ($14k). Two things caused it. These
companies are not clients: they hire in bulk for their customers' work, not to automate their own. And
the ROI summed `number_of_vacancies` from every ad without a limit, so one bulk ad claimed dozens of
positions, and repeated ads for one role were added up again.

## Decision
- **ROI.** A role (occupation group plus normalised title) counts once however many ads repeat it; the
  largest vacancy count wins. One ad counts at most `roi_limits.max_vacancies_per_ad` (5) positions. The
  company total stops at `roi_limits.company_cap_usd` (12,000): about six full-time office roles at the
  profile's salaries and shares, the most we can defend in a first email. Both limits are in
  `profiles/<agency>.yaml`. The value stays an estimate in the API, Airtable and dashboard.
- **Non-clients.** `exclusion_rules` in the profile hold name patterns per reason (public sector, staffing
  or recruitment, contact centre or BPO, known non-client names). The public-sector org-number rule stays in
  code. A match sets `companies.excluded_reason` to the reason and the pattern. Such companies are kept, and
  the lead queries, stats, digest, dashboard and Airtable sync skip them. The scoring prompt also tells the
  LLM to score staffing, recruiting and BPO companies 10 or lower.
- **Re-scoring.** `make reprocess` runs a `process` run with `stored_only`: stored signals, enrichments and
  cached scores, so it makes no JobTech calls and no site fetches.

## Alternatives
- **Delete excluded companies.** Loses the evidence and re-adds them on the next collect.
- **Match on industry or SNI.** JobTech ads carry neither, and website facts come after aggregation.
  The prompt rule covers companies whose enrichment reveals the business.
- **Cap only the company total.** Still lets a bulk ad dominate the ranking below the cap.

## Consequences
- The name heuristic can miss a contact centre with a neutral name or flag a client whose name contains a
  keyword; the reason is stored, so a wrong flag is easy to find and fix in the profile.
- Companies already synced to Airtable stay there as stale rows until removed by hand.
- Re-scoring after a profile change costs one LLM call per lead whose scoring input changed.
