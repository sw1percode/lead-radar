-- Swedish companies are keyed by org number; companies without one keep the (country, name_key) key.
ALTER TABLE companies
    ADD COLUMN org_number text UNIQUE CHECK (org_number ~ '^[0-9]{10}$'),
    ADD COLUMN city       text;

ALTER TABLE companies DROP CONSTRAINT companies_country_name_key_key;
CREATE UNIQUE INDEX companies_country_name_key_idx ON companies (country, name_key) WHERE org_number IS NULL;

-- Still whitelisted fields only. company_url is the employer's public website, used for enrichment.
ALTER TABLE signals
    ADD COLUMN org_number  text CHECK (org_number ~ '^[0-9]{10}$'),
    ADD COLUMN company_url text,
    ADD COLUMN role_id     text,
    ADD COLUMN role        text,
    ADD COLUMN vacancies   smallint NOT NULL DEFAULT 1 CHECK (vacancies > 0);

CREATE INDEX signals_org_number_idx ON signals (org_number);
