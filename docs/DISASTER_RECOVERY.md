# LifeConnect database and certificate recovery

## Recovery point and responsibilities

A recovery point pairs a PostgreSQL custom-format dump with the completed files in the API and scheduler's shared `generated_certificates` volume (`/code/app/static/images/certificates`). The database contains donor and administrator records, blood requests, certificate ownership and delivery audit records, and pending erasures. Copying the database and certificate volume at different times can resurrect erased files or lose newly issued certificates. A live copy of the PostgreSQL data directory is unsuitable for this procedure.

**Proposed objectives for operator approval.** Take a paired backup at least daily, and before risky migrations. A 24-hour RPO depends on at least one successful, recoverable off-site copy every 24 hours. Page the backup owner when that window is missed. A proposed 4-hour RTO covers retrieval, provisioning, restoration, privacy reconciliation, checks and controlled cutover. Neither objective is measured at production scale. Record timings and sizes at a representative quarterly drill and following storage or major-version changes. If the write pause or data-loss window is unacceptable, choose a coordinated snapshot and PostgreSQL WAL/PITR design before adopting this procedure.

The data owner must approve retention, legal holds, erasure-register ownership and location. The existing proposal is 30 days. Keep its lifecycle consistent across object versions and replicas. There is no automatic backup deletion in this tool. See [Data retention](DATA_RETENTION.md). The platform owner operates backups and monitors failures. A separate recovery operator controls restores and the custodian controls decryption. Record timestamp, release, revision, archive identifier, verification outcome and timings in restricted operations records. Keep row values, certificate names, passwords and connection strings out of tickets and logs.

## Prepare the storage and tools

- Use trusted Python 3.11+ and PostgreSQL clients (`psql`, `pg_dump`, `pg_restore`, `createdb`) on PATH. Match source and target server major versions and use the corresponding client major version for routine recovery. Compose specifies PostgreSQL 16. Provision the destination with the same encoding, locale provider, collation and required extensions.
- Use an encrypted, access-controlled staging filesystem for all work. Capture and extraction write plaintext **inside** that filesystem. On Windows provision restrictive ACLs first. On Unix the utility requests private directories and a private file creation mask. The local archive filesystem must support hard links for exclusive publication. Keep capture scratch, archive output and recovery volumes outside the repository and application web root.
- The archive tool uses GnuPG and the full, independently verified recipient fingerprint. The backup operator imports only that public key into a dedicated keyring. The recovery custodian controls the matching private key and its unlock method on a separate recovery host. Keep an independently protected escrow copy and document who can authorize access. Before changing recipients, run a synthetic encrypt/decrypt drill with the new key. Retain access to retired keys through the last retained archive and any approved hold. [GnuPG key and trust options](https://gnupg.org/documentation/manuals/gnupg/GPG-Configuration-Options.html)
- Store encrypted archives in a separate failure domain and account with authenticated transport, versioning and retention controls compatible with approved erasures. Restrict capture credentials to creating objects. Separate storage read, private-key access, restore, lifecycle and catalog permissions. Verify the archive against the independently authenticated catalog before decryption. The bundle's internal hashes detect damage to its paired files and metadata, while the separately controlled catalog authenticates the archive digest.
- Prepare PostgreSQL roles and grants, host configuration, application release, deployment manifests, TLS certificates and secrets through their own restricted recovery channels. A database dump omits cluster roles and server configuration. Restore intentionally omits original object ownership, grants and tablespace placement. Use a dedicated restore owner and reapply the reviewed runtime and migration grants before application startup.
- Redis contains expiring rate-limit counters. Its persistent volume is outside the database/certificate bundle. Never substitute process-local throttling during recovery. Keep sensitive routes closed until the shared store is healthy and any lost counter windows have elapsed, or use an approved recovery of the same Redis state. Keep the erasure register independent of the bundle.

## Create a recovery point

1. Obtain a maintenance window. Block incoming writes, drain requests and background email/certificate tasks, and stop all API replicas, scheduler jobs, migration processes, and other database or certificate writers. Verify quiet database clients and quiescent volume activity. Keep PostgreSQL available. The CLI confirmation records the operator's assertion. It cannot stop independent writers.
2. Mount the **actual** certificate volume read-only and verify its identity against the deployment. An empty mount is legitimate only after the operator confirms that no certificates should be present. Use an explicit database account able to dump every application table and sequence. Set `PGHOST`, `PGPORT`, `PGUSER` and a restricted `PGPASSFILE` in this shell. For remote access configure `PGSSLMODE=verify-full` and a trusted CA. Do not place credentials in arguments. Use a clean libpq environment without unrelated service, database or session overrides.
3. From the repository root, choose a **new** directory under an existing encrypted parent. Substitute approved paths and the source database name.

   ```sh
   python scripts/recovery_bundle.py backup --database lifeconnect --certificates /mnt/lc-certificates --output /secure-staging/point-001 --writers-stopped
   ```

4. Require exit zero and the manifest. Resume the previous writer state after the paired capture is complete, then seal the captured files on the backup host. The archive preserves certificate modification times through nanosecond precision supported by the source filesystem.

   ```sh
   python3 scripts/recovery_archive.py seal --bundle /secure-staging/point-001 \
     --gpg-home /etc/lifeconnect/backup-public-keys --recipient "$RECOVERY_FINGERPRINT" \
     --output /secure-archives/point-001.lc-recovery.gpg
   ```

5. Record the output SHA-256, encrypted byte length, point ID, UTC capture time, Alembic revision, image digests and key fingerprint in trusted operations records. Upload the encrypted file using the approved create-only identity under a unique point ID. Verify the stored byte length, exact object version and SHA-256 using an independently trusted read or verified provider checksum. Have the catalog owner authenticate that record and mark the off-site point usable. Keep production release and certificate volume metadata restricted. A local archive that has not passed the off-site checks does not satisfy the RPO. Quarantine incomplete attempts and retry with a fresh output path. Manage scratch, object versions, archived keys and legal holds through the approved lifecycle. The scripts never remove completed backup points.

## Schedule capture on an approved Linux host

Use `scripts/scheduled_recovery_backup.sh` with the PostgreSQL 16 clients, GnuPG, Python 3.11+, Bash and `flock`. Set `LIFECONNECT_BACKUP_DATABASE`, `LIFECONNECT_BACKUP_CERTIFICATES`, `LIFECONNECT_BACKUP_SCRATCH`, `LIFECONNECT_BACKUP_ARCHIVES`, `LIFECONNECT_BACKUP_GPG_HOME`, `LIFECONNECT_BACKUP_RECIPIENT`, `LIFECONNECT_BACKUP_QUIESCE` and `LIFECONNECT_BACKUP_RESUME` in a protected service environment file. Set `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSFILE`, and verified TLS settings as needed. Use a private route and a read-only mount of the actual certificate volume. Keep the password and private recovery key out of this environment file. Run the script under a dedicated identity that can read the backup inputs and execute the preapproved hooks. Coordinate it with the deployment and operator-maintenance lock so that migrations and emergency actions cannot overlap it.

- The quiesce hook verifies the approved window, deployment identity, expected mount and current writer state before altering anything. It fails closed when it cannot verify the state or share the deployment lock. It enters maintenance, drains pending work, stops API and scheduler writers, asserts all database and certificate writes are paused, and leaves PostgreSQL running. Record its progress in `LIFECONNECT_BACKUP_RUN_DIR` so the resume hook can recover from a partial quiesce. Check for migrations, unmanaged writers and standby operators separately. A shell exit code alone cannot verify writers outside the hook's scope.
- The resume hook is idempotent. Restore only the writer state recorded in the run directory. For this Compose deployment, the hooks can use the project-scoped `lc stop api scheduler` and `lc start --wait --wait-timeout 180 api scheduler` when both were active before the pause. Verify readiness before releasing maintenance. The wrapper attempts the resume hook after capture or failure. A hard stop, host failure or failed resume requires the on-call operator to verify writer state before reopening service. [Compose start](https://docs.docker.com/reference/cli/docker/compose/start/)
- Provision and verify both hook paths with synthetic failure drills before enabling a timer. A provisional daily timer example follows. Replace the time and paths with the approved maintenance schedule and service account. `Persistent=false` avoids an immediate catch-up on restart outside the selected window. Review timer wake behavior and require the window check in the hook as well. [systemd timer semantics](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)

```ini
# /etc/systemd/system/lifeconnect-backup.service
[Unit]
Description=Capture a paired LifeConnect recovery point

[Service]
Type=oneshot
User=lifeconnect-backup
WorkingDirectory=/opt/lifeconnect/current
EnvironmentFile=/etc/lifeconnect/backup.env
UMask=0077
TimeoutStartSec=150min
TimeoutStopSec=3min
ExecStart=/usr/bin/bash /opt/lifeconnect/current/scripts/scheduled_recovery_backup.sh
```

```ini
# /etc/systemd/system/lifeconnect-backup.timer
[Unit]
Description=LifeConnect backup maintenance window

[Timer]
OnCalendar=*-*-* 02:30:00 UTC
Persistent=false

[Install]
WantedBy=timers.target
```

In authorized staging, validate the units with `systemd-analyze verify`, execute the service once, and inspect its journal and off-site catalog entry before enabling the timer. Monitor failed captures, failed resumes, local free space, unsuccessful transfers, catalog verification failures and the age of the newest usable off-site point. Escalate a missed 24-hour window under the provisional RPO. The backup identity leaves plaintext scratch on protected storage for the approved lifecycle to manage. Budget that space, including space for quarantined attempts. [Operations and escalation](OPERATIONS.md)

## Restore, verify and roll back

1. Select the approved point and object version from the independent catalog. Retrieve that exact version using the read-only recovery identity into private staging, then have the custodian make the correct GnuPG key available to the private recovery keyring and agent. Supply the digest from the independently authenticated catalog. The archive tool compares it before extracting any plaintext and publishes a bundle manifest only after decryption and integrity checks succeed. Quarantine failed or incomplete attempts, and use new private paths for retries. Treat dumps as executable SQL from the authenticated backup producer.

   ```sh
   python3 scripts/recovery_archive.py unseal --archive /secure-recovery/point-001.lc-recovery.gpg \
     --sha256 "$APPROVED_CATALOG_SHA256" --gpg-home /secure-recovery/private-keyring \
     --output /secure-recovery/point-001-unsealed
   ```

   Provision a separately network-isolated PostgreSQL cluster with no application connections, email egress, scheduler or production routes. Point `PGHOST`, `PGPORT`, `PGUSER` and `PGPASSFILE` at that cluster. Verify its identity independently. The restore owner needs database creation permission in that cluster. Choose a new private output directory.

   ```sh
   python3 scripts/recovery_bundle.py restore --bundle /secure-recovery/point-001-unsealed \
     --output /secure-recovery/drill-001 --isolated-cluster
   ```

2. Record the generated `lc_recovery_...` database name. The tool checks the manifest's revision and locale metadata and verifies input hashes before allocating a destination. It then copies and verifies certificate bytes and timestamps, creates a fresh database from template0, checks locale defaults, restores in one transaction, and compares the Alembic revision. It does not replace a database or use PostgreSQL's clean/drop option. The restored certificate directory is under the new output directory. A failed attempt can leave private files and an empty or unapproved new database. Quarantine that pair, preserve diagnostic evidence, and retry into fresh destinations.
3. With outbound services still disabled, compare donor, admin, request and audit counts with trusted recovery-point records. Check joined request/hospital/response counts, donor-linked audit records and pending erasure rows. Confirm constraints are present and valid. Spot-check authorized certificate bytes against the private manifest copy. Some accepted or expired certificates are intentionally absent. Reconcile unexpected omissions and orphan files before cutover. Run the application revision paired with the dump; perform any later schema upgrade separately.
4. Replay and verify **approved** erasures made after the backup using the restricted register. Review a pending receipt already in the dump through the existing erasure workflow. An approval whose request was created after the recovery point can lack a corresponding receipt. The privacy owner and DBA must use an approved isolated replay procedure for those cases, verify database and file removal, and hold cutover until reconciliation is complete. Keep pending removals hidden. Reconcile post-backup account deactivations, password changes, administrator privileges and uncertain relay deliveries from trusted records. Apply the authorized sign-out procedure on the isolated target after replay and before serving traffic. Use a fresh application signing key for the recovered deployment under the approved secret-rotation procedure. The SQL below checks the generated recovery-database name, advances donor and administrator token versions, revokes stored refresh sessions and clears outstanding OTP codes in one transaction. Independently verify cluster identity and the target database first. Verify old tokens fail and a fresh synthetic login succeeds before allowing traffic.

   ```sh
   psql -X -v ON_ERROR_STOP=1 -d "$RECOVERY_DATABASE" -f scripts/revoke_restored_sessions.sql
   ```
5. Reapply least-privilege grants, provision the shared Redis and application configuration, and set the correct owner and permissions on the restored certificate volume. Exercise authenticated donor/admin reads, a matching blood-request join, a private certificate download and denied unauthorized access with synthetic identities. Keep scheduler and real SMTP disabled during verification. Record actual RPO/RTO and obtain sign-off before any traffic change.
6. Record the restored revision, joins and constraints, certificate access, the completed privacy and credential checks, and the observed recovery point and elapsed time. Retain the original pair through the approved rollback window. Obtain the incident lead, DBA and data owner's sign-off before cutover. Keep quarantined artifacts isolated until the authorized retention process handles them.

## Failed deployment and rollback

1. Enter the agreed maintenance state and stop writers. Record the failed release, image digests, migration status, actual database revision, recovery point and whether the new release accepted writes. Review API, scheduler and edge readiness and restricted migration diagnostics. The incident lead decides when to restore service and records that decision.
2. **Application-only failure with a compatible schema.** Rehearse the previous API and scheduler image revision check and smoke tests against a disposable clone of the actual schema. Pin the previously verified API, scheduler and frontend images by digest in the approved rollback Compose overlay. Keep the current database and certificate volume paired when both remain compatible. Start those known images with `--no-build` and only the authorized pull policy. Retain the current Redis volume when it is healthy and compatible. Verify readiness, private certificate access, session handling and an authorized admin read before reopening traffic.

   Prepare an overlay outside the repository using the approved image references in the form `registry/repository@sha256:...`.

   ```yaml
   services:
     api:
       image: ${LIFECONNECT_ROLLBACK_API_IMAGE:?select the approved prior API digest}
     scheduler:
       image: ${LIFECONNECT_ROLLBACK_SCHEDULER_IMAGE:?select the approved prior scheduler digest}
     frontend:
       image: ${LIFECONNECT_ROLLBACK_FRONTEND_IMAGE:?select the approved prior frontend digest}
   ```

   Use the same project name and protected env file as the deployed stack. With the reviewed images already present, run the equivalent of the commands below in an authorized rehearsal. Start the scheduler only after reconciliation and approval to resume jobs.

   ```sh
   lc_rollback() {
     docker compose --project-name "${LIFECONNECT_COMPOSE_PROJECT:?select the existing project}" \
       --env-file "$LIFECONNECT_ENV_FILE" -f docker-compose.yml \
       -f docker-compose.prod.yml -f "$LIFECONNECT_ROLLBACK_OVERLAY" "$@"
   }
   lc_rollback config --quiet
   lc_rollback up -d --no-deps --no-build --pull never --wait api frontend
   ```

3. **Failed or incompatible migration.** Keep writers stopped. A partially applied revision requires the DBA to inspect actual schema and transaction state. A downgrade is a separate recovery action requiring proof on a disposable clone and explicit acceptance of data loss. Revision `0015` drops the stored availability preference on downgrade. When compatibility is uncertain, restore the verified database and certificate pair into separate destinations and use its paired images. Reconcile post-point writes, password or privilege changes and approved erasures before cutover. [Migration procedure](setup.md#postgresql-provisioning-and-migration)
4. **Failure after cutover.** Freeze the current target before reverting and record all post-cutover writes. Preserve both pairs. Reconcile those writes and erasures under the data owner's approval before switching the database and certificate volume together. Confirm read/write boundaries and Redis rate limits before reopening traffic. Keep SMTP and scheduled work paused until their owners finish reconciliation and approve resume. Escalate an unavailable archive, missing custody key, unexplained schema, or unverifiable erasure to the incident lead. [Incident and readiness checks](OPERATIONS.md)

## Repeat the isolated drill

Run `python -m pytest -q -s tests/test_recovery_bundle.py` in the project test environment with PostgreSQL client/server tools and GnuPG on PATH. The drill uses temporary password-authenticated loopback clusters, isolated GnuPG keyrings and synthetic data. It tests encryption and decryption, catalog digest mismatch, corrupted archive failure, key separation and non-overwrite behavior. The full drill tests schema, a fresh retry after a failed restore, paired certificate bytes and timestamps, application access, replay of an approved erasure whose pending receipt was in the bundle, and account-scoped and bulk revocation. The `DR_METRICS` output measures local backup, seal/decrypt, restore and verification durations, bundle size and request counts after initial cluster setup. The local drill does not measure secured off-site retrieval, escrow access, staging volume ownership or production RPO/RTO. Test those before release.
### Rolling back the mail outbox

Revision `0016` can be downgraded to `0015` only while the outbox is empty. Stop writers and the scheduler before any rollback. If any pending, failed, uncertain or completed delivery exists, the downgrade refuses to proceed. Restore the verified database and certificate backup pair to separate destinations, with its matching application images. Keep SMTP disabled while the mail owner reconciles delivery receipts and post-backup activity before cutover. Preserve the original database for reconciliation.

### Applying approved local archive retention

After the data owner records a retention period and legal holds are cleared, preview eligible encrypted archives using `python scripts/prune_recovery_archives.py --directory "$ARCHIVES" --retention-days "$APPROVED_DAYS"`. The tool reports a count and requires an explicit period. Verify the independent off-site catalog and recovery key custody before adding `--apply`. Run under the archive owner's restricted account in a private directory, with archive writers stopped. The tool handles only scheduled encrypted archive names, skips linked and recent files, and leaves plaintext scratch directories for the separate secure-storage procedure. The retention test deletes only synthetic files created by that test. External object versions and legal holds require the provider owner's lifecycle policy.
