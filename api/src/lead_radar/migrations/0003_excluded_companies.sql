-- Non-clients (contact centres, staffing, public sector) stay in the database with the reason they were
-- excluded; the lead queries, the digest, the dashboard and the Airtable sync skip them.
ALTER TABLE companies
    ADD COLUMN excluded_reason text CHECK (excluded_reason <> '');
