\set ON_ERROR_STOP on

-- Run after Alembic as the app object owner or a database administrator.
-- This assumes the dedicated LifeConnect database and public application schema.
BEGIN;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO lifeconnect_runtime;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO lifeconnect_runtime;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER
    ON TABLE public.alembic_version FROM lifeconnect_runtime;
COMMIT;
