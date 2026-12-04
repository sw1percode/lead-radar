# 6. Plain SQL migrations with a small runner

Date: 2026-12-04 · Status: accepted

## Context
The schema changes stage by stage, so it needs versioned migrations that run the same way locally, in CI and
on the VM. The API talks to Postgres through asyncpg with hand-written SQL, and every line has to be easy to
explain.

## Decision
Migrations are numbered `.sql` files in `api/src/lead_radar/migrations/`, shipped inside the API image.
`lead_radar/migrate.py` applies the pending ones in file-name order, one transaction per file, records them in
`schema_migrations`, and holds an advisory lock so two processes cannot migrate at once. A one-shot compose
service `migrate` runs it before the API starts. Applied files are never edited; changes go forward as new files.
The API and migrations connect as `lead_radar_app`, the owner of the database; the superuser is only for
bootstrap.

## Alternatives
- **Alembic.** The standard tool, but it brings SQLAlchemy and `env.py` boilerplate into a project that does
  not otherwise use them, and our migrations would still be raw SQL inside Python.
- **dbmate.** Plain SQL with down sections, but a separate binary that every developer needs to run the DB tests.

## Consequences
- No new runtime dependency; the mechanism is one short module. Tests add testcontainers as a dev dependency.
- No down migrations: a bad migration is fixed by the next one.
- Database tests start the real Postgres image with the real init script through testcontainers, so Docker
  must be running for `make test`.
- A Postgres volume created before this ADR has no `lead_radar_app` role. Upgrade it once: add
  `POSTGRES_APP_PASSWORD` to `.env`, `docker compose up -d postgres`, then
  `docker compose exec postgres bash /docker-entrypoint-initdb.d/01-roles.sh`, then `make up`.
