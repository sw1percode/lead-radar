-- Closed sets are text + CHECK instead of ENUM types: adding a value is then a one-line migration.
-- Runs are never deleted, so run_id foreign keys have no index.

CREATE DOMAIN country_code AS text CHECK (VALUE ~ '^[A-Z]{2}$');

CREATE TABLE runs (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind            text NOT NULL CHECK (kind IN ('collect', 'process')),
    idempotency_key text NOT NULL UNIQUE,
    status          text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'succeeded', 'failed')),
    stats           jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(stats) = 'object'),
    error           text,
    started_at      timestamptz NOT NULL DEFAULT now(),
    finished_at     timestamptz,
    CHECK ((status = 'running') = (finished_at IS NULL)),
    CHECK ((status = 'failed') = (error IS NOT NULL))
);

CREATE TABLE companies (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name       text NOT NULL,
    name_key   text NOT NULL,
    country    country_code NOT NULL,
    domain     text CHECK (domain = lower(domain)),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    -- The upsert key. Merging companies that share a domain is a stage 4 rule, not a constraint.
    UNIQUE (country, name_key)
);

-- updated_at tracks changes to the company row itself and must not depend on callers. The WHEN clause
-- keeps no-op upserts from marking every company as changed on each run.
CREATE FUNCTION set_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END
$$;

CREATE TRIGGER companies_set_updated_at
    BEFORE UPDATE ON companies
    FOR EACH ROW
    WHEN (OLD.* IS DISTINCT FROM NEW.*)
    EXECUTE FUNCTION set_updated_at();

-- Only whitelisted posting fields: raw payloads often carry recruiter names and emails.
CREATE TABLE signals (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source       text NOT NULL CHECK (source IN ('dou', 'jobtech', 'work_ua', 'robota_ua')),
    external_id  text NOT NULL,
    company_name text NOT NULL,
    company_id   bigint REFERENCES companies ON DELETE SET NULL,
    title        text NOT NULL,
    url          text NOT NULL,
    country      country_code NOT NULL,
    location     text,
    posted_at    timestamptz,
    is_routine   boolean,
    run_id       bigint NOT NULL REFERENCES runs,
    collected_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source, external_id)
);

CREATE INDEX signals_company_id_idx ON signals (company_id);

CREATE TABLE enrichments (
    company_id    bigint PRIMARY KEY REFERENCES companies ON DELETE CASCADE,
    website       text NOT NULL,
    facts         jsonb NOT NULL CHECK (jsonb_typeof(facts) = 'object'),
    pages_fetched smallint NOT NULL CHECK (pages_fetched >= 0),
    content_hash  text NOT NULL,
    run_id        bigint NOT NULL REFERENCES runs,
    fetched_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE scores (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id      bigint NOT NULL REFERENCES companies ON DELETE CASCADE,
    input_hash      text NOT NULL,
    score           smallint NOT NULL CHECK (score BETWEEN 0 AND 100),
    reasons         jsonb NOT NULL CHECK (jsonb_typeof(reasons) = 'array'),
    service         text NOT NULL,
    roi_monthly_usd numeric(12, 2) CHECK (roi_monthly_usd >= 0),
    outreach_draft  text,
    model           text NOT NULL,
    run_id          bigint NOT NULL REFERENCES runs,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (company_id, input_hash)
);

CREATE TABLE llm_calls (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    purpose       text NOT NULL CHECK (purpose IN ('extraction', 'scoring', 'outreach')),
    model         text NOT NULL,
    input_tokens  integer NOT NULL CHECK (input_tokens >= 0),
    output_tokens integer NOT NULL CHECK (output_tokens >= 0),
    cost_usd      numeric(10, 6) NOT NULL CHECK (cost_usd >= 0),
    run_id        bigint NOT NULL REFERENCES runs,
    created_at    timestamptz NOT NULL DEFAULT now()
);

-- The monthly budget cap sums cost by created_at.
CREATE INDEX llm_calls_created_at_idx ON llm_calls (created_at);

CREATE TABLE feedback (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id  bigint NOT NULL REFERENCES companies ON DELETE CASCADE,
    verdict     text NOT NULL CHECK (verdict IN ('take', 'not_ours')),
    channel     text NOT NULL CHECK (channel IN ('telegram', 'airtable', 'dashboard')),
    external_id text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (channel, external_id)
);

CREATE INDEX feedback_company_id_idx ON feedback (company_id);
