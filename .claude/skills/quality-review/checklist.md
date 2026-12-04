# Lead Radar quality checklist

Each item is something a senior reviewer would reject in a pull request. A finding needs a concrete fix;
matters of taste with no clear cost are not findings.

## 1. Generated-code tells (delete first)

- **Narrating comments and docstrings.** A comment that restates the next line, a module docstring that
  repeats the file name, `Args:/Returns:` blocks that repeat the type hints. Keep only a why, a
  non-obvious contract, or a gotcha.
- **Template leftovers.** Vite logo and CSS, `version: 0.0.0`, unused scripts, fonts that are never loaded,
  `uv init` boilerplate, framework defaults nobody chose.
- **Speculative code.** Settings, env vars, parameters, make targets, dependencies, interfaces or extension
  points that no code path in the repo uses yet. Add them in the stage that needs them. Exception:
  `.env.example` documents every planned variable up front, each block labelled with its stage.
- **Stubs.** Functions or targets that only raise or print "not implemented", `TODO` without an owner,
  `pass` bodies, skipped tests.
- **Defensive noise.** `try/except` that only re-raises or logs and continues, `None` checks on values that
  cannot be `None`, validation repeated after Pydantic already did it, broad `except Exception`.
- **Redundant shape.** Two fields that always change together, a bool that means two things, wrapper
  functions or classes that only forward a call, a one-off helper used once and named `utils`.
- **Second tools.** Two libraries or checkers doing one job (two HTTP clients, two type checkers, two
  formatters, a hand-rolled fake where `AsyncMock` or `httpx.MockTransport` fits).
- **Copied commands.** The same check or build command written out in more than one place. CI calls `make`
  targets for every check and build; only setup steps (checkout, toolchain, dependency install) are raw.
- **Drifting versions.** Each tool version has one source: `api/uv.lock` for Python tools,
  `dashboard/pnpm-lock.yaml` for Node tools. Pre-commit `rev`s and action versions must match them.
  Docker images use exact version tags (`postgres:16.16-alpine`), not floating ones.
- **Edit artifacts.** Stacked blank lines, half-renamed identifiers, stale references to removed things.

## 2. Structure and design

- **Layers.** `sources/` fetch and parse only. Normalization, dedup and scoring are pure functions over
  models. SQL lives in the db layer only. FastAPI handlers validate input, call one service function and
  map errors to HTTP status. n8n holds no business logic.
- **Dependency direction.** Domain code does not import FastAPI, httpx, asyncpg or an LLM SDK. IO sits at the
  edges, so the core is tested without mocks.
- **Errors.** One custom exception family per layer, translated at the boundary (`SourceError` → skipped
  source with a run note; `DatabaseUnavailableError` → 503). No error is swallowed silently.
- **Configuration.** Values come from `Settings` or `profiles/<agency>.yaml`. No `os.environ` reads inside
  modules, no agency-specific constants in code, no side effects at import time.
- **Data shapes.** Pydantic models at every boundary (HTTP, LLM output, source payloads). No
  `dict[str, Any]` travelling between layers. Closed sets are `Literal` or `Enum`.
- **Idempotency.** Every write has a natural key and is an upsert; a repeated n8n call does not duplicate
  rows, messages or LLM spend.
- **Functions.** One job each, early returns, at most two levels of nesting, no boolean flag that switches
  behavior (split the function instead).

## 3. Efficiency

- **Async.** No blocking calls in async code (`requests`, `time.sleep`, sync file or DB IO). One shared
  `httpx.AsyncClient` per run, not per request. Concurrency against a source is bounded and rate-limited.
- **Database.** No N+1 queries. Bulk writes use `executemany`, `unnest` or `COPY`. Every `WHERE`/`JOIN`
  column in a new query has an index or a stated reason not to. Select the columns you use.
- **LLM.** Cache by content hash; do not rescore a company whose inputs did not change. Structured output
  instead of parsing prose. Token usage and cost are recorded per call.
- **Airtable.** Only changed records, batches of 10; the free plan has 1,000 calls a month.
- **No premature optimization.** Caches, pools and concurrency without a measured need are findings too.

## 4. Readability

- Names use the domain words from `docs/architecture.md` (company, signal, posting, run, score) the same
  way everywhere. No `data`, `info`, `result`, `handle`, `process`, `manager` as a whole name.
- A function reads top to bottom without jumping. Magic numbers get a name.
- Type hints are precise; no `Any` in a public signature.

## 5. Tests

- Tests check behavior through the public interface, not that a mock was called with the arguments the
  code just passed it. Asserting that a resource was released (connection closed) is behavior.
- A comment or docstring that promises behavior ("fails at startup") has a test proving it.
- Similar cases are one parametrized test. Fixtures are real, anonymized payloads, not invented shapes.
- Every bug fix comes with the test that would have caught it.

## 6. Frontend, infra, CI

- React: small components, no `any`, data fetching outside presentational components, no unused props.
  Visual polish belongs to the `ux-reviewer` agent.
- Compose: images pinned, ports bound to `127.0.0.1`, no unused services or env vars, and every variable
  it reads is documented in `.env.example`.
- Makefile: every target CI or a human runs has a `##` help line.
- Dockerfile: multi-stage, non-root, no dev dependencies in the runtime image.
- CI: calls `make` targets, caches dependencies, builds the arm64 image.
