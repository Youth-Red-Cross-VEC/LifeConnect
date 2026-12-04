# LifeConnect production release checklist

**Release decision is NO-GO.** Use this checklist on authorized staging. Production execution requires passing the release gates, completing the cumulative remediation stage, closing the historical exposure incident and receiving explicit owner authorization. [Phase 6 completion report](../PHASE_6_COMPLETION_REPORT.md) · [Remediation backlog](../FINAL_REMEDIATION_BACKLOG.md)

## Before deployment

- [ ] Record the approved source revision, release ID, reviewers, incident and rollback contacts, maintenance window and previous image digests. Verify the candidate has passed the hosted Python, PostgreSQL 16, Redis, frontend/browser, dependency, secret scanning, build and image security gates. Verify repository protection and retain signed or independently authenticated evidence. [Pipeline](../.github/workflows/ci.yml) · [Dependency and image management](supply-chain.md)
- [ ] Provision a patched Linux host and a supported Docker Engine with Compose 2.24.4 or newer. Prepare encrypted database and certificate volumes, writable space for retained logs, a private operator channel, restricted Docker administration and time synchronization. Give the API and scheduler storage ownership compatible with UID `1000`. Confirm resources and connection limits against the approved load profile. [Container runtime verification](setup.md#container-runtime-and-linux-verification)
- [ ] Rehearse the release on isolated Linux with Python 3.11, PostgreSQL 16, authenticated Redis and synthetic accounts. Verify migrations from clean and supported historical schemas, private certificate storage, critical workflows, scheduler shutdown, fault recovery, alerts and production-scale recovery. Use staging-only TLS and SMTP capture, along with staging-specific reCAPTCHA keys. Match production settings and dependencies where environment-specific values permit. [Staging procedure](STAGING.md)
- [ ] Provision separate operator, runtime and migration env files and the Redis password file outside the source tree. Verify privileges, backups, approved DNS records, publicly trusted TLS, renewal, restrictive inbound firewall and authorized providers. Treat `VITE_*` as public, and record the permitted production site key in release metadata. The frontend is built with that public key and uses same-origin `/api/`. [Application environment](setup.md#deployment-settings) · [Provider verification](setup.md#provider-verification) · [DNS and firewall](setup.md#domain-dns-and-inbound-access)
- [ ] Build the API and frontend once on the approved isolated builder. Scan these images and the pinned PostgreSQL and Redis images. Publish them only through the approved release process and record the selected platform, immutable digests, image IDs and scanner database evidence. The frontend candidate that goes to production must contain the production public site key. Scan staging's separate frontend artifact as well. [Build and scan commands](setup.md#container-runtime-and-linux-verification)
- [ ] Verify a paired encrypted database and certificate recovery point and its off-site inventory. Confirm expected schema, migration compatibility, owner-approved erasure replay, credential recovery, logging, alert recipients, retention and RPO/RTO. Preserve the prior release's prepared rollback configuration. [Backup and rollback](DISASTER_RECOVERY.md) · [Operations and escalation](OPERATIONS.md)

## Approved promotion and startup

Use the existing Compose project name and the approved production operator env file. After granting production authorization, set the application image variables in the protected operator file to the recorded digests. `LIFECONNECT_API_RELEASE_IMAGE` supplies the API, scheduler and migration job. `LIFECONNECT_FRONTEND_RELEASE_IMAGE` selects the built frontend edge image. The release overlay also requires `LIFECONNECT_POSTGRES_IMAGE` and `LIFECONNECT_REDIS_IMAGE`. A registry reference must match the approved platform and end in `@sha256:` followed by its full digest.

```sh
set -e
: "${LIFECONNECT_COMPOSE_PROJECT:?Set the approved existing project name}"
: "${LIFECONNECT_ENV_FILE:?Set the protected absolute operator env file}"
lc_release() {
  docker compose --project-name "$LIFECONNECT_COMPOSE_PROJECT" --env-file "$LIFECONNECT_ENV_FILE" \
    -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.release.yml "$@"
}
lc_release --profile migration config --quiet
images=$(lc_release --profile migration config --images)
printf '%s\n' "$images" | awk '
  $0 !~ /@sha256:[0-9a-f]+$/ || length(substr($0, index($0,"@sha256:") + 8)) != 64 { invalid=1 }
  END { exit (NR == 0 || invalid) }'
```

Compare the resolved image list to the independently recorded release inventory. Use the approved registry identity to preload those references with `lc_release --profile migration pull api frontend postgres redis`. The API digest is shared by scheduler and migration. Verify the preloaded image IDs and platform against the release inventory. Review the project and data volume names. Keep traffic in approved maintenance, drain and stop existing API and scheduler writers, and take the paired recovery point before mutating an existing database. Keep existing database and Redis volumes attached. On a fresh database, provision the bootstrap, migration and runtime grants before applying Alembic. [Database role provisioning](setup.md#postgresql-provisioning-and-migration)

After those safeguards and the PostgreSQL role review, run the sequence in a shell that exits on error. Run the migration once. The application startup verifies that the deployed migration state is at head. The `--pull never` and `--no-build` flags require preloaded artifacts. Leave the scheduler paused while post-deploy verification starts.

```sh
set -e
lc_release up -d --no-build --pull never --wait --wait-timeout 180 postgres redis
lc_release --profile migration run --rm --no-deps --pull never migrate
lc_release --profile migration run --rm --no-deps --pull never migrate python -m alembic check
lc_release exec -T postgres sh -ec 'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < scripts/grant_database_runtime.sql
lc_release up -d --no-build --pull never --wait --wait-timeout 180 api frontend
lc_release exec -T api python -m alembic current --check-heads
lc_release exec -T frontend nginx -t
```

Keep traffic in maintenance if a command fails. Review the actual schema, prior image compatibility and paired backup before selecting a rollback. Keep database and certificate state together and reconcile any writes and erasures since the chosen point. Use only the approved rollback plan. [Failed deployment and rollback](DISASTER_RECOVERY.md#failed-deployment-and-rollback)

## After deployment

- [ ] Verify the actual image IDs against the release inventory. Confirm Python 3.11, PostgreSQL 16, migration head `0017`, runtime grants, Redis authentication, service readiness and private volume ownership. Check a non-root API can write its certificate volume and the edge cannot access that storage.
- [ ] From an authorized external vantage point, check HTTP-to-HTTPS redirect, validated public certificate chain, HSTS, frontend navigation and same-origin `/api/v1/health`. Verify all enabled IP families, absence of internal ports and public denial of private paths. Use the staged synthetic workflow suite and explicitly approved accounts and recipients for production smoke checks. [External TLS and smoke commands](setup.md#certificate-installation-and-renewal)
- [ ] Confirm safe structured logs and correlation IDs, appropriate readiness on Redis or database fault during authorized rehearsal, and approved delivery telemetry. Verify backup scheduling, retention and an alert path independent of application SMTP. Approve the staged login, role access, notification, and protected certificate evidence.
- [ ] Start exactly one scheduler with `lc_release up -d --no-build --pull never --wait scheduler` after the release owner approves background work. Check container status, scheduler startup and the next expected job outcomes. Confirm any queued notification replay is authorized. [Monitoring procedures](OPERATIONS.md#scheduler-and-email)
- [ ] Record observed errors, latency, storage, backup point and verification times through the approved stabilization window. Release maintenance only with owner sign-off. Record the release, rollback window and escalation responsibility in the restricted operations record.
