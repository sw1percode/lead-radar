---
name: add-connector
description: Procedure for adding a new job source connector to Lead Radar — research, fixture, parser, tests, registration, docs. Use whenever a new source (job board, API, feed) is added.
argument-hint: "<source-name>"
---

Add the source `$ARGUMENTS`. Do the steps in order; do not write code before step 1 says the source is usable.

1. **Research.** Run the `source-researcher` agent. It writes `docs/sources/<source>.md` and saves an
   anonymized sample response. If the recommendation is `do not use`, stop and report why.
2. **Fixture.** Keep 1–3 small anonymized responses in `api/tests/fixtures/<source>/` (one normal page,
   one edge case such as an empty page or missing salary). No personal data.
3. **Connector.** One module, `api/src/lead_radar/sources/<source>.py`, implementing the connector
   interface from `sources/base.py`: fetch raw postings for a time window and map them to the shared
   `RawPosting` model. Inside the module only: source-specific URLs, auth, pagination and field mapping.
   - async `httpx`, the shared client with the project `User-Agent`;
   - the rate limit from the research doc; retries with backoff on 429/5xx only;
   - a source-specific exception subclass for unrecoverable errors.
4. **Parser tests** with the `test-engineer` agent: mapping of every field, pagination end, empty result,
   429 retry, malformed item skipped and logged. Transport is mocked; no network.
5. **Register** the connector in the source registry and add its settings (keys, country list) to
   `config.py` and `.env.example` with a comment.
6. **Docs.** Row in `docs/sources/README.md` → `in use`. Source list in `README.md`. A line in the
   `STATUS.md` decisions log if anything deviated from the research doc.
7. `make lint && make test`, then the `code-reviewer` and `security-privacy-reviewer` agents.
