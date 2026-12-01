\set ON_ERROR_STOP on
-- Run as the restore owner on an independently verified, isolated recovery cluster.
BEGIN;
DO $$
BEGIN
    IF current_database() !~ '^lc_recovery_[0-9a-f]{32}$' THEN
        RAISE EXCEPTION 'Session revocation requires a newly restored LifeConnect recovery database';
    END IF;
END
$$;

UPDATE public.donor_details SET token_version = token_version + 1;
UPDATE public.admin_details SET token_version = token_version + 1;
UPDATE public.refresh_tokens SET revoked_at = now() AT TIME ZONE 'UTC' WHERE revoked_at IS NULL;
DELETE FROM public.otp_codes;
COMMIT;
