# Isolated staging deployment

Use a Linux Docker host with Compose 2.24.4 or later. Staging reuses the production Python 3.11, PostgreSQL 16, Redis and Nginx models. Apply the staging overlay last. It uses the `lifeconnect-staging` project, private data and mail networks, and separate persistent PostgreSQL, Redis and certificate volumes. The edge network uses `172.29.0.0/24` and trusts only Nginx at `172.29.0.10`. Confirm the subnet and loopback HTTPS port are free before starting. Keep any production data, provider accounts, credentials and backups outside this environment.

Only Nginx is published, at `127.0.0.1:8443` by default. The overlay publishes HTTPS only because the production HTTP redirect assumes port 443. Access a remote staging host over an approved private connection or SSH tunnel after deployment authorization. Keep the same HTTPS hostname and port in browser and API requests.

## Provision staging inputs

Use separate, protected files outside the checkout. Generate independent URL-safe database, Redis, SMTP and signing secrets according to the setup guide. The bootstrap and runtime PostgreSQL passwords are distinct. The app's Redis URL is derived from staging settings and must match the mounted Redis password file. Use `.env.staging` or equivalent protected files with mode `0600`. [Secret provisioning](setup.md#docker-deployment)

Example operator interpolation file at `/etc/lifeconnect/staging/operator.env`:

```dotenv
POSTGRES_PASSWORD=
LIFECONNECT_STAGING_RUNTIME_PASSWORD=
LIFECONNECT_STAGING_REDIS_PASSWORD=
LIFECONNECT_DOMAIN=staging.lifeconnect.example.test
LIFECONNECT_TLS_DIR=/etc/lifeconnect/staging/edge-tls
VITE_RECAPTCHA_SITE_KEY=
LIFECONNECT_APP_ENV_FILE=/etc/lifeconnect/staging/app.env
LIFECONNECT_MIGRATION_ENV_FILE=/etc/lifeconnect/staging/migration.env
LIFECONNECT_REDIS_PASSWORD_FILE=/etc/lifeconnect/staging/redis-password
LIFECONNECT_STAGING_SMTP_DIR=/etc/lifeconnect/staging/smtp
# LIFECONNECT_STAGING_HTTPS_PORT=8443
# LIFECONNECT_STAGING_MAIL_IMAGE=axllent/mailpit:v1.34.0
```

Fill the blank values privately. Use the production-compatible image lines from the setup guide. Record reviewed digests for an approved staging release. The staging app env file holds only staging application secrets and tuning. Minimum inputs:

```dotenv
SECRET_KEY=
RECAPTCHA_SECRET_KEY=
GOOGLE_MAPS_API_KEY=
MAIL_PASSWORD=
```

The overlay pins `APP_ENV=staging`, the internal database and Redis destinations, and the SMTP endpoint. For health-only rehearsals on a reserved `.test` hostname, use synthetic non-empty provider inputs. reCAPTCHA stays enforced and these inputs cannot pass the live provider challenge. For browser flows that require reCAPTCHA, use an approved staging hostname and matching separate v3 keys. Keep Maps on a separate restricted staging project, or use a synthetic value for health-only rehearsals. [Provider settings](setup.md#provider-verification)

The separate `migration.env` contains only `DATABASE_URL`, shaped as `postgresql+asyncpg://lifeconnect_migrator:<staging-migration-password>@postgres:5432/lifeconnect_staging`. The job rejects an external host or another database. Set the Redis password file to one line with the same value as `LIFECONNECT_STAGING_REDIS_PASSWORD`.

### HTTPS and mail capture

Install `fullchain.pem` and `privkey.pem` for the staging hostname in the edge TLS directory. For a local rehearsal, trust the temporary issuing certificate explicitly and map the hostname to loopback for each request. Use the DNS-01 procedure only for an authorized hostname and issuance. [DNS and TLS procedure](setup.md#domain-dns-and-inbound-access)

Mailpit accepts authenticated STARTTLS from the API and only recipients ending in `@example.com`. It has an internal-only network with no published SMTP or web UI and no relay or forwarding configuration. Its mailbox is temporary and limited to 100 messages, 24 hours and 10 MB per message. Use synthetic names, recipients and attachments. Pin the reviewed Mailpit image digest for staging and include it in image scanning. [Mailpit SMTP settings](https://mailpit.axllent.org/docs/configuration/smtp/) · [Runtime options](https://mailpit.axllent.org/docs/configuration/runtime-options/)

Place `ca.pem`, `server.pem`, `server-key.pem` and `auth.txt` in `LIFECONNECT_STAGING_SMTP_DIR`. The server certificate must include `DNS:mailpit` and be signed by the staging mail CA. Mount only the public CA into the API and scheduler. Keep the CA's private key offline after issuance. An isolated local CA and leaf can be generated from that directory as follows:

```sh
umask 077
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj '/CN=LifeConnect staging mail CA' \
  -addext 'basicConstraints=critical,CA:TRUE' -addext 'keyUsage=critical,keyCertSign,cRLSign' \
  -keyout ca-key.pem -out ca.pem
openssl req -new -newkey rsa:2048 -nodes -subj '/CN=mailpit' -keyout server-key.pem -out server.csr
printf '%s\n' 'basicConstraints=critical,CA:FALSE' 'extendedKeyUsage=serverAuth' 'subjectAltName=DNS:mailpit' > server.ext
openssl x509 -req -in server.csr -CA ca.pem -CAkey ca-key.pem -CAcreateserial -days 14 \
  -extfile server.ext -out server.pem
```

Create `auth.txt` with one `staging:<SMTP password>` entry matching the staging app's `MAIL_PASSWORD`. Mailpit also supports bcrypt hashes in that file. Keep the secret directory operator-controlled and allow only the Mailpit UID `65532` to read the mounted private key and authentication file. On a standard rootful Linux Docker host, set their numeric owner to `65532:65532` and mode to `0600`. The public certificate and CA files may be `0644`. Check Docker's UID mapping when using a remapped or rootless daemon. [Mailpit password files](https://mailpit.axllent.org/docs/configuration/passwords/)

## Validate, migrate and start

After startup, use this staging project for the synthetic observability and alert rehearsal. Record redacted results and keep staging alerts separate from production alerts. [Operations rehearsal](OPERATIONS.md#incident-troubleshooting-and-staging-rehearsal)

From the repository root, use a clean operator shell and this project-scoped command. Check the resolved model using `config --quiet` to avoid printing credentials.

```sh
export LIFECONNECT_ENV_FILE=/etc/lifeconnect/staging/operator.env
lc_staging() {
  docker compose --project-name lifeconnect-staging --env-file "$LIFECONNECT_ENV_FILE" \
    -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.staging.yml "$@"
}
lc_staging --profile migration config --quiet
lc_staging --profile migration pull postgres redis mailpit
lc_staging --profile migration build api scheduler frontend migrate
lc_staging up -d --wait postgres redis mailpit
lc_staging exec postgres sh -ec 'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

On first initialization, run the role provisioning SQL from the production guide inside that `psql` session. Use only staging passwords. The session targets `lifeconnect_staging` and creates the restricted `lifeconnect_migrator` and `lifeconnect_runtime` roles. Then run the staging migration and grants. [PostgreSQL role SQL](setup.md#postgresql-provisioning-and-migration)

```sh
lc_staging --profile migration run --rm migrate
lc_staging --profile migration run --rm migrate python -m alembic check
lc_staging exec -T postgres sh -ec 'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < scripts/grant_database_runtime.sql
lc_staging up -d --no-build --wait --wait-timeout 180
lc_staging ps
lc_staging exec -T api python --version
lc_staging exec -T postgres postgres --version
lc_staging exec -T api python -m alembic current --check-heads
lc_staging exec -T frontend nginx -t
lc_staging exec -T mailpit /mailpit readyz
curl --fail --cacert /absolute/path/to/staging-edge-ca.pem \
  --resolve staging.lifeconnect.example.test:8443:127.0.0.1 \
  https://staging.lifeconnect.example.test:8443/api/v1/health
```

Expect Python 3.11, PostgreSQL 16, Alembic at the shipped head and a healthy API response. Substitute the actual staging hostname, port and CA path. Verify relay handoff using the app's SMTP settings and a synthetic recipient:

```sh
lc_staging exec -T api python -c 'import asyncio; from app.config import get_settings; from app.services.email_service import EmailService; assert asyncio.run(EmailService(get_settings()).send_email("smoke@example.com", "Staging smoke", "Synthetic only"))'
```

Use an authorized container shell to inspect synthetic messages via `http://mailpit:8025/api/v1/messages` on the internal network. Keep message bodies, OTPs and attachments out of shared logs and tickets.

### Seed synthetic fixtures

Run the guarded loader once after the migrations and grants. It requires `APP_ENV=staging`, `--staging`, the restricted runtime role and the dedicated empty staging database. Use a distinct policy-compliant password if login is needed. The example passes it through stdin from a private Bash shell:

```sh
read -rs -p 'Synthetic account password: ' staging_seed_password
printf '\n'
printf '%s\n' "$staging_seed_password" | lc_staging exec -T api sh -ec \
  'IFS= read -r DEV_SEED_PASSWORD; export DEV_SEED_PASSWORD; exec python /code/scripts/load_dev_data.py --staging --full'
unset staging_seed_password
```

The full fixture adds two synthetic administrators, ten synthetic donors, and example hospital and request data. Omit `--full` for the single bootstrap administrator. The loader checks for existing admins or donors and refuses a second seed or an environment mismatch. Start with a newly migrated empty database. Running the loader without a seed password leaves password login disabled. Do not restore production data into staging.

## Shut down

Use `lc_staging stop` for a pause and `lc_staging down` to remove containers and project networks while retaining the staging PostgreSQL, Redis and certificate volumes. Keep volume deletion outside the standard shutdown procedure. The Mailpit mailbox is temporary and clears on shutdown. Record the configuration, image digests, revision, TLS trust and smoke results before advancing to workflow verification.
