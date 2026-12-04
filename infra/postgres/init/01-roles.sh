#!/usr/bin/env bash
# Postgres runs this once, on the first start of an empty volume. Every statement is guarded so it can
# also be re-run by hand: docker compose exec postgres bash /docker-entrypoint-initdb.d/01-roles.sh
set -euo pipefail

psql -v ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v app_db="$POSTGRES_DB" -v app_pw="$POSTGRES_APP_PASSWORD" \
  -v n8n_pw="$N8N_DB_PASSWORD" -v ro_pw="$POSTGRES_RO_PASSWORD" <<'SQL'
-- The app role owns the app database, which in Postgres 15+ also makes it the owner of schema public.
-- The API and migrations connect as this role; the superuser is only for bootstrap.
SELECT format('CREATE ROLE lead_radar_app LOGIN PASSWORD %L', :'app_pw')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'lead_radar_app') \gexec
ALTER DATABASE :"app_db" OWNER TO lead_radar_app;

SELECT format('CREATE ROLE n8n LOGIN PASSWORD %L', :'n8n_pw')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'n8n') \gexec
SELECT 'CREATE DATABASE n8n OWNER n8n'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'n8n') \gexec

SELECT format('CREATE ROLE lead_radar_ro LOGIN PASSWORD %L', :'ro_pw')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'lead_radar_ro') \gexec
ALTER ROLE lead_radar_ro SET default_transaction_read_only = on;

-- Each login role reaches only its own database; `postgres` is for the superuser only.
REVOKE CONNECT ON DATABASE postgres FROM PUBLIC;
REVOKE CONNECT ON DATABASE n8n FROM PUBLIC;
REVOKE CONNECT ON DATABASE :"app_db" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"app_db" TO lead_radar_ro;

GRANT USAGE ON SCHEMA public TO lead_radar_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO lead_radar_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE lead_radar_app IN SCHEMA public GRANT SELECT ON TABLES TO lead_radar_ro;
SQL
