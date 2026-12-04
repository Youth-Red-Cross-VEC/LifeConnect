# Project Setup Guide for LifeConnect

For an approved production promotion, follow the [release checklist](RELEASE_CHECKLIST.md). It links the environment reference, Linux rehearsal, prebuilt image handoff, smoke checks and rollback procedures. The Phase 6 production decision is **NO-GO**.

This guide will walk you through the setup process for running the LifeConnect project locally.
The project uses **FastAPI** for the backend and **React/Vite** for the frontend.

## Prerequisites

Ensure that the following are installed on your system:

- **Python 3.11+** (the Docker image and `pyproject.toml` both target 3.11)
- **uv**: Fast Python package installer and resolver.
- **Node.js 24 LTS and npm**: For running the frontend.
- **PostgreSQL 16**: required. The quickest way is the loopback-only dev override (set `POSTGRES_PASSWORD`
  in `.env` first; see "Docker deployment" below):
  `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres`. SQLite is not a supported
  database for the app (it is only used by the automated tests).

## Setup Steps

### 1. Clone the Repository

Start by cloning the project repository:

```bash
git clone https://github.com/your-repo-url/lifeconnect.git
cd lifeconnect
```

### 2. Backend Setup

The backend uses `uv` for dependency management.

1. Create a virtual environment and install dependencies:
   ```bash
   uv venv
   # Activate the virtual environment (Windows)
   .venv\Scripts\activate
   # Activate the virtual environment (Mac/Linux)
   source .venv/bin/activate

   uv pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and fill in the values. The settings are read by `app/config.py`.
   **The app will not start until `SECRET_KEY` is a real secret**: it must be at least 32 characters and must
   not be a placeholder (`CHANGE_ME`, `your-secret-key-here`, ...), in every environment. Generate one with
   `python -c "import secrets; print(secrets.token_hex(32))"`. The test suite pins its own key and never reads
   your `.env`, so the steps in this guide work on a fresh clone.
   ```plaintext
   APP_ENV=development
   DATABASE_URL=postgresql+asyncpg://lifeconnect:<your POSTGRES_PASSWORD>@localhost:5432/lifeconnect
   SECRET_KEY=<python -c "import secrets; print(secrets.token_hex(32))">
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=30
   REFRESH_TOKEN_EXPIRE_DAYS=30

   # Email settings (note the MAIL_ prefix)
   MAIL_SERVER=smtp.gmail.com
   MAIL_PORT=587
   MAIL_USERNAME=your_email@gmail.com
   MAIL_PASSWORD=your_app_password
   MAIL_FROM=your_email@gmail.com
   MAIL_USE_TLS=True

   GOOGLE_MAPS_API_KEY=your-google-maps-api-key
   ```

3. Run Database Migrations:
   ```bash
   alembic upgrade head
   ```
   `alembic upgrade head` applies pending revisions for local setup. Production uses the separately
   approved migration job and a verified backup. The retired
   `personal_details.aadhar_number` column is left in place (nullable) so old values are not lost
   by accident. To remove it permanently, take a backup and then run, deliberately:
   `LIFECONNECT_ALLOW_AADHAAR_DROP=1 python scripts/drop_aadhaar_column.py --i-have-a-backup`
   (it prints how many rows hold a value and refuses without both the env flag and the backup flag).

4. (Optional) Load synthetic development data with `python scripts/load_dev_data.py` (bootstrap admin only) or
   `python scripts/load_dev_data.py --full` (2 admins, 10 donors, hospitals and requests). Password login is disabled for these accounts by default.
   Set a private `DEV_SEED_PASSWORD` in the loader process environment if local login is needed.
   The loader refuses production and any database that already holds an admin or donor.

5. Start the FastAPI server:
   ```bash
   uvicorn app.main:app --reload
   ```
   The backend will be available at `http://localhost:8000`.

6. (Optional) Run the background jobs (request expiry, donor reactivation, age increments) in a separate
   process: set `SCHEDULER_ENABLED=true` and run `python -m app.scheduler_worker`.

### Deployment settings

| Setting | Dev / test | Production |
| ------- | ---------- | ---------- |
| `SECRET_KEY` | A generated key, 32+ characters | Same, in **every** environment. Placeholders and short keys are rejected at startup. |
| `APP_ENV`, `DEBUG`, `ENABLE_DOCS` | `development`, `false`, unset (docs on). Use `test` for standalone HTTPS tests. The pytest fixtures pin development protocol behavior with isolated settings. | `staging` and `production` use the same startup policy. Debug must be off and docs default off. Production Compose pins `production`, `false`, `false`. |
| `LIFECONNECT_DOMAIN`, `ALLOWED_ORIGINS` | Domain unset. Default CORS allows localhost. | Set one lowercase DNS hostname for Nginx and API Host validation. CORS defaults to `[]` for same origin. Additional browser origins must be exact HTTPS origins. Compose reads `PRODUCTION_ALLOWED_ORIGINS`. |
| `DATABASE_URL` | Use a local PostgreSQL URL. Base Compose constructs the URL from `POSTGRES_*`. | Supply the restricted runtime URL in the app env file and a separate owner role URL in the migration env file. Use independent generated passwords (20+ characters). The API and scheduler check runtime privileges at startup. |
| `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`, `DATABASE_POOL_TIMEOUT`, `DATABASE_POOL_RECYCLE` | `20`, `10`, `30`, `1800` | Same defaults. Times are in seconds. Budget up to 30 connections per API process and up to 4 for the scheduler, plus migration and operations connections. |
| `ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS` | `HS256`, `15`, `7` | Keep these defaults unless an approved policy requires a change. |
| `APP_NAME`, `APP_VERSION` | `LifeConnect API`, `1.0.0` | API metadata and health diagnostics. Set the version to the deployed release identifier. |
| `SCHEDULER_ENABLED` | `false` | `false` on every web worker; `true` on exactly **one** dedicated scheduler process (`docker compose` runs it as the `scheduler` service) |
| `SCHEDULER_TIMEZONE`, `RUN_SCHEDULER` | `Asia/Kolkata`, `true` | Use the approved IANA time zone. Keep `RUN_SCHEDULER=true` on the dedicated worker. |
| `RECAPTCHA_ENFORCED` | `false` | `true`: login **and the public blood-request form** require a valid `recaptcha_token` and fail closed with 400 |
| `RECAPTCHA_SECRET_KEY`, `VITE_RECAPTCHA_SITE_KEY` | Optional when enforcement is off. | Supply a matching v3 key pair bound to this environment's hostname. The site key is public. Keep the secret key in server runtime settings. |
| `GOOGLE_MAPS_API_KEY`, `GOOGLE_MAPS_BASE_URL` | Use a stub with a synthetic key for isolated tests. | Use a server-side key restricted to the Distance Matrix API and approved egress IPs. Deployed modes pin the built-in Google HTTPS endpoint. |
| `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM`, `MAIL_USE_TLS`, `MAIL_CA_FILE` | Use an isolated sink in tests. `MAIL_CA_FILE` optionally adds a trusted SMTP CA. | Supply an authenticated STARTTLS relay, typically on `587`, and an authorized sender address. TLS is mandatory. Staging uses an internal relay and a dedicated CA. |
| `RATE_LIMIT_PER_MINUTE` | `60` | Default per-IP limit for routes without their own limit |
| `AUTH_RATE_LIMIT` | `5/minute` | Per IP and operation for login, registration and reset confirmation |
| `PASSWORD_RESET_RATE_LIMIT` | `3/minute` | Per IP and operation for reset, enrollment and invitation code delivery |
| `ACCOUNT_AUTH_RATE_LIMIT` | `10/10 minutes` | Across IPs for the same canonical email and login, registration or reset-confirmation operation |
| `ACCOUNT_CODE_SEND_RATE_LIMIT` | `3/10 minutes` | Across IPs for a recipient and code-delivery operation |
| `SUPPORT_QUERY_RATE_LIMIT` | `5/minute;30/hour` | Per IP for support query submission |
| `BLOOD_REQUEST_RATE_LIMIT` | `5/minute;30/hour` | Dedicated per-IP limit on the public blood-request form (it emails the admins) |
| `ADMIN_NOTIFY_MAX_RECIPIENTS` | `20` | A new request sends ONE email, BCC'd to at most this many active admins |
| `OTP_TTL_SECONDS` / `OTP_MAX_ATTEMPTS` | `600` / `5` | The attempt budget belongs to the window: requesting a new code does not reset it, so after the allowed wrong guesses a user waits for the window to end |
| `RATE_LIMIT_STORAGE_URI` | `memory://` for one local process | Use an authenticated URI in the app env file. Set the same generated URL-safe password (20+ characters) in the Redis secret file. For a host install, install `requirements-redis.txt`. |
| `DONATION_COOLDOWN_DAYS` | `90` | Days a donor stays unavailable after a recorded donation. |
| `NOTIFY_INCLUDE_CONTACT` | `true` | Controls whether donor notifications include the attendant phone number. Set it according to the approved notification policy. |
| `CERT_RETENTION_DAYS`, `CERT_FONT_PATH` | `30`, unset | Cleanup depends on the scheduler. Set the approved retention period. A custom font must be readable inside the API container. |

Separate staging and production credentials, databases, Redis instances, TLS material and provider accounts. Use synthetic identities in staging. The main setup steps and `.env.example` describe development. [Staging deployment guide](STAGING.md)

Each operation has its own budget. Account counters use a keyed digest of the normalized address. IP counters use the ASGI peer after Uvicorn applies its trusted-proxy rules. IPv4-mapped addresses share their IPv4 bucket, and IPv6 clients share a bucket within a /64. Keep Nginx as the only trusted forwarding peer. A quota rejection from the IP or account limiter includes a Retry-After duration in seconds. Keep the same signing secret and Redis configuration across replicas. Each worker uses the same Redis database in the production Compose overlay.

**Production Redis.** Mount a protected file containing one randomly generated URL-safe password using `LIFECONNECT_REDIS_PASSWORD_FILE`. Use that value in the app's `redis://:<password>@redis:6379/0` URI. Keep Redis on the internal data network. Its startup script writes a private config to tmpfs and delegates to the official entrypoint. The authenticated health check reads the mounted secret. Restrict access to Docker and resolved app environments. Use authenticated TLS (`rediss://`) for Redis connections crossing a network trust boundary. Provision separate Redis instances and volumes for staging and production. API replicas in each environment share a store and signing key.

Rate-limit counters expire at the end of their windows. Protected routes return HTTP 503 with a retry interval during a store outage or counter write failure. Redis reconnects on subsequent requests. Production uses an initial 128 MiB Redis `maxmemory` ceiling and `noeviction` so memory pressure cannot silently remove live quota keys. Validate that ceiling under staging load. Reserve extra host memory for server overhead, client and AOF buffers, and AOF rewrites. Budget up to 32 connections per API worker. The named volume stores AOF data with once-per-second fsync, so a host crash can lose recent increments. Preserve the volume when recreating Redis. A changed signing key starts fresh identity buckets. [Redis eviction behavior](https://redis.io/docs/latest/reference/eviction/)

### Docker deployment

For local Docker use, set the generated `SECRET_KEY` and `POSTGRES_PASSWORD` in `.env`, then run
`docker compose up --build`. The base file serves the frontend at `http://127.0.0.1` and requires no TLS files.
Leave the frontend site key empty if local reCAPTCHA enforcement is off. Add `docker-compose.dev.yml`
only for local debugging when you need the API or PostgreSQL published on loopback.

On the production host, use Docker Compose 2.24.4 or later and combine the base and production files.
Use the approved DNS and firewall plan below. The production overlay
enforces production mode, reCAPTCHA, private Redis rate limiting and disabled debug mode and API docs.
The frontend and API share an origin. If a separate HTTPS client requires CORS, set
`PRODUCTION_ALLOWED_ORIGINS` to a JSON array of exact HTTPS origins. Its default is `[]`.

Set these in the host's protected `.env` file, using values issued for this deployment:

| Setting | Value |
| --- | --- |
| `LIFECONNECT_DOMAIN` | Lowercase public DNS hostname, without a scheme, path or port |
| `LIFECONNECT_TLS_DIR` | Absolute path to the dedicated host certificate directory |
| `VITE_RECAPTCHA_SITE_KEY` | Public reCAPTCHA v3 site key registered for the production hostname |
| `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_PASSWORD` | Bootstrap role, name and password for bundled PostgreSQL. Set these in the operator Compose env file. Put the bootstrap password only there. Use a dedicated bootstrap name such as `lifeconnect_bootstrap`. |
| `LIFECONNECT_ENV_FILE` | Set in the shell to the same absolute path used for `docker compose --env-file`. In production this is the operator interpolation file. The base development workflow uses it as the app env file and defaults to `.env`. |
| `LIFECONNECT_APP_ENV_FILE` | Protected absolute path to the API and scheduler file. Include the restricted `DATABASE_URL`, authenticated `RATE_LIMIT_STORAGE_URI`, `SECRET_KEY`, server-side reCAPTCHA key and mail and Maps settings. |
| `LIFECONNECT_MIGRATION_ENV_FILE` | Protected absolute path to a separate file containing only `DATABASE_URL` for the migration role. The `migration` service profile is invoked explicitly. |
| `LIFECONNECT_REDIS_PASSWORD_FILE` | Protected absolute path to the root-readable Redis password file. Store a single URL-safe value and mirror it into the app Redis URI through the secret manager. |

Provision mail and Maps as described above. Production Compose sets `VITE_API_URL` empty so requests use same-origin `/api/`. Treat every `VITE_*` value as public and rebuild the frontend when its site key changes. The API health check connects on loopback using the deployment hostname in its Host header. Use that same header for direct private probes. Provision the operator, app, migration and Redis files as distinct files with mode `0600` outside the checkout. The app file excludes bootstrap and migrator credentials. The migrator file excludes signing keys and provider credentials.

**Secret provisioning and rotation.** Generate the database, Redis and signing secrets independently in a secret manager or with `python -c "import secrets; print(secrets.token_urlsafe(48))"` in a private operator terminal. Restrict access to the deployment account, Docker daemon and secret manager. Use `config --quiet` to avoid printing resolved settings. Use a clean operator environment because exported variables override Compose interpolation values. Changing `POSTGRES_PASSWORD` in the env file leaves existing database role credentials in place. Coordinate the role change and client restart. Coordinate a Redis password change with the secret-file and client URI updates. Recreate Redis to remount the updated file and retain its named volume. Rotate the signing key across all API processes in one cutover and plan for reauthentication and fresh rate-limit identity buckets. Restart the relevant services for server-side provider key changes. Verify health and provider checks before retiring old credentials. Incident-related rotation and session revocation require owner approval. [Historical exposure runbook](HISTORY_SCRUB.md)

#### PostgreSQL provisioning and migration

Use a dedicated PostgreSQL 16 database. The bootstrap role provisions the two app roles. `lifeconnect_migrator` owns app schema objects and runs Alembic. `lifeconnect_runtime` is shared by the API and scheduler. It can read and write application rows and read the revision, with schema creation and migration metadata writes denied. Keep a separate backup identity with the approved read grants. For an external database crossing a trust boundary, use verified TLS and the approved CA. [PostgreSQL 16 schema privileges](https://www.postgresql.org/docs/16/ddl-schemas.html#DDL-SCHEMAS-PRIV)

On a newly provisioned environment, export `LIFECONNECT_ENV_FILE` and use the following helper from the project root. Start the data services before the API. In a private terminal, open an interactive bootstrap `psql` session and set prompted passwords from the secret manager.

```sh
export LIFECONNECT_ENV_FILE=/etc/lifeconnect/production.env
lc_compose() {
  docker compose --env-file "$LIFECONNECT_ENV_FILE" -f docker-compose.yml -f docker-compose.prod.yml "$@"
}
lc_compose config --quiet
lc_compose up -d --wait postgres redis
lc_compose exec postgres sh -ec 'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

```sql
CREATE ROLE lifeconnect_migrator LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE lifeconnect_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
\password lifeconnect_migrator
\password lifeconnect_runtime
REVOKE ALL ON DATABASE :"DBNAME" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"DBNAME" TO lifeconnect_migrator, lifeconnect_runtime;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO lifeconnect_migrator;
GRANT USAGE ON SCHEMA public TO lifeconnect_runtime;
\q
```

For an existing installation, rehearse on a restored copy. Inventory the current revision, application object owners and inherited privileges. Have the DBA transfer only reviewed application objects in the dedicated database to `lifeconnect_migrator`, including `alembic_version`. Avoid a cluster-wide ownership transfer. Review outstanding revisions and check their preconditions using counts or approved restricted procedures. These include case-insensitive donor and admin email collisions, invalid donation units, shared response IDs, negative OTP attempts and duplicate normalized hospital identities. Do not stamp over an unverified migration failure.

Take a verified paired backup before upgrading. For a populated system, use an approved maintenance window and stop API and scheduler writers. Run just one migration job. The runtime role performs the revision check on API startup. New tables need the reviewed grants, so reapply them after each migration. Do not start the API after a failed migration or grants step. The commands below are for the isolated build and rehearsal stack. Production uses the prebuilt image procedure. [Paired recovery procedure](DISASTER_RECOVERY.md) · [Approved promotion](RELEASE_CHECKLIST.md#approved-promotion-and-startup)

```sh
lc_compose --profile migration build migrate
lc_compose --profile migration run --rm migrate python -m alembic current
lc_compose --profile migration run --rm migrate
lc_compose --profile migration run --rm migrate python -m alembic check
lc_compose exec -T postgres sh -ec 'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < scripts/grant_database_runtime.sql
```

Expect head `0017` for this revision. The app uses pool pre-ping and recycling, with 5-second PostgreSQL connection and 30-second command timeouts. Budget connection capacity for each process and for migration, backup and operations clients. If a migration fails, keep writers stopped, record the current revision and compare it with the recovery point. Test the prior image against the actual resulting schema. Use an approved downgrade only after proving compatibility and acceptable data loss on a restored copy. Otherwise restore the coordinated database and certificate recovery point and reconcile later writes and erasures before resuming traffic. Avoid automatic downgrade as a recovery response.

#### Provider verification

- **SMTP.** Use an authenticated STARTTLS relay and an authorized sender. The client verifies the relay certificate. A single send permits at most one retry after a connection failure. It does not replay submissions after uncertain acceptance. Batch sends count full relay acceptance and stop when transport loss makes acceptance ambiguous. Relay acceptance does not prove inbox delivery. Verify authentication, TLS, SPF/DKIM/DMARC policy and inbox placement with an authorized sandbox account and synthetic recipients. Persistent delivery across worker crashes is tracked in the backlog.
- **reCAPTCHA v3.** Issue matching per-environment keys for the approved hostname and keep provider origin verification enabled. The deployed server requires a successful verification, a score of at least 0.5, the expected form action and the configured hostname. The verifier uses a 5-second HTTP timeout and rejects failures. Exercise both login and request forms with the staging key pair. [reCAPTCHA v3 response and action](https://developers.google.com/recaptcha/docs/v3)
- **Maps.** Restrict the server key to the actual egress IPs and the Distance Matrix API. Confirm project entitlement for that legacy endpoint, billing limits and quota. The distance helper uses a 10-second HTTP timeout and returns an unavailable result on malformed or failed responses. The current application has no route calling the helper. Verify separately using approved synthetic addresses and review privacy handling before any real lookup. [Maps Platform key restrictions](https://developers.google.com/maps/api-security-best-practices)

#### Domain, DNS and inbound access

Set `LIFECONNECT_DOMAIN` to the approved lowercase public hostname. Create its `A` record for the public IPv4 ingress address. Add `AAAA` only after verifying that the IPv6 ingress reaches the same Nginx service on ports 80 and 443. If the DNS zone already uses CAA, verify that its policy allows the chosen CA. Check the published records from an external resolver before switching traffic. An approved direct connection and a CDN or load balancer have different source-IP trust requirements. [Let's Encrypt IPv6 guidance](https://letsencrypt.org/docs/ipv6-support/)

| Inbound destination | Access policy |
| --- | --- |
| TCP 80 and 443 | Public ingress to Nginx for direct hosting. If a CDN or load balancer terminates ingress, restrict the origin to its approved address ranges and any required private operator access. |
| SSH or administrator management | Keep on a VPN or an approved administrator source allowlist. |
| PostgreSQL `5432`, Redis `6379`, Uvicorn `8000`, Nginx internal probe `8081`, Docker API | Keep private. Verify from a separate host that the addresses are unreachable on each enabled IP family. |

Apply ingress policy at the hosting provider's firewall and the appropriate Docker forwarding policy on the host. Docker can route published traffic before UFW sees it. Keep Docker's bridge firewalling enabled and verify rules against the configured Docker firewall backend. [Docker packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/)

#### Certificate installation and renewal

Use a CA-issued certificate covering the configured hostname. Use an ACME DNS-01 plugin supported by the approved DNS provider to issue it before starting Nginx. Provision a credential scoped to the required challenge record or delegated challenge zone and keep it accessible only to the ACME client. Install the chosen DNS authenticator, supply its provider-specific credential arguments, and create the certificate lineage for `LIFECONNECT_DOMAIN`. DNS-01 renewals use the same authenticator without an HTTP challenge directory. [Let's Encrypt DNS-01](https://letsencrypt.org/docs/challenge-types/#dns-01-challenge)

With the hostname in `LIFECONNECT_DOMAIN` and the installed plugin name in `DNS_AUTHENTICATOR`, use the following Certbot command structure. Append the plugin's required credential-file and propagation options before running it. Confirm the renewal schedule using the installed package's timer or scheduler.

```sh
certbot plugins
certbot certonly --authenticator "$DNS_AUTHENTICATOR" --preferred-challenges dns \
  --cert-name "$LIFECONNECT_DOMAIN" -d "$LIFECONNECT_DOMAIN"
```

Copy the chain and matching key into the dedicated directory as `fullchain.pem` and `privkey.pem`. Keep the key at mode `0600`, keep the directory under restricted operator access, and ensure the Nginx master can read both files. Compose mounts the directory read-only into Nginx, outside the public document root. Generated donor certificates use a separate private API volume.

After applying the database migration and grants, start production services with the installed TLS pair and the approved immutable images. Use the release overlay and `--no-build --pull never` with the preloaded digests. [Approved promotion and smoke checks](RELEASE_CHECKLIST.md#approved-promotion-and-startup)

For Certbot, enable its scheduled renewal service and configure a deploy hook for this certificate lineage. Have the hook verify that the new certificate covers the expected hostname and that its public key matches the new private key. Under a shared deployment lock, copy the pair from `$RENEWED_LINEAGE` to temporary files in the mounted host directory, set permissions, and rename them into place. Keep a protected copy of the previous matching pair. Run the commands below from the deployment directory while the lock is held. Keep the prior pair until the served certificate has been checked. [Certbot renewal and deploy hooks](https://eff-certbot.readthedocs.io/en/stable/using.html#renewing-certificates)

```sh
export LIFECONNECT_ENV_FILE=/etc/lifeconnect/production.env
docker compose --env-file "$LIFECONNECT_ENV_FILE" -f docker-compose.yml -f docker-compose.prod.yml exec -T frontend nginx -t &&
docker compose --env-file "$LIFECONNECT_ENV_FILE" -f docker-compose.yml -f docker-compose.prod.yml exec -T frontend nginx -s reload
```

On an approved staging lineage, run `certbot renew --cert-name "$LIFECONNECT_DOMAIN" --dry-run` and exercise the deployment hook. The dry-run hook option uses the current active certificate. Check the served serial after reload. If validation or reload fails, restore the previous matched pair under the same deployment lock, validate it, reload and verify what Nginx presents. Monitor certificate expiry and renewal and reload failures. [Certbot dry-run options](https://eff-certbot.readthedocs.io/en/stable/man/certbot.html)

After authorized public setup, verify from a separate machine with standard CA trust. Substitute the approved hostname and repeat with `curl -4` and `curl -6` for the published address families. The expected HTTP response is a 308 to the same hostname and path over HTTPS. Expect a valid chain and HSTS over HTTPS. Check both TLS 1.2 and TLS 1.3 and exercise the reCAPTCHA forms in staging. A loopback result with a temporary certificate establishes local TLS behavior only.

```sh
domain=lifeconnect.example.org
dig +short A "$domain"
dig +short AAAA "$domain"
dig +short CAA "$domain"
curl -sS -I "http://$domain/"
curl --fail --tlsv1.2 --tls-max 1.2 -sS -I "https://$domain/"
curl --fail --tlsv1.3 --tls-max 1.3 -sS -I "https://$domain/"
curl --fail -sS "https://$domain/api/v1/health"
openssl s_client -connect "$domain:443" -servername "$domain" -verify_hostname "$domain" -verify_return_error </dev/null
```

For a code rollback, use the previous verified HTTPS images and configuration and retain the PostgreSQL and Redis volumes.

**Proxy boundary.** Nginx replaces the incoming forwarding headers with its own connection values.
Uvicorn trusts only the pinned Nginx address, `172.28.0.10`. PostgreSQL and Redis join an isolated
data network, and the API has no published ports in production. If you put a load balancer or CDN in
front of Nginx, restrict direct ingress and configure Nginx to trust only that provider's verified addresses
before using its client IP metadata. Keep Uvicorn's trust limited to Nginx.

The CSP allows the required reCAPTCHA, font and icon hosts. Google documents the required paths in its
[reCAPTCHA CSP guidance](https://developers.google.com/recaptcha/docs/faq#im_using_content-security-policy_csp_on_my_website._how_can_i_configure_it_to_work_with_recaptcha).
HSTS is sent on HTTPS responses, including
API and static asset responses. Production refresh cookies are Secure, HttpOnly and SameSite=Strict.
The API image installs the pinned runtime sets in `requirements.txt` and `requirements-redis.txt`.

Nginx redirects HTTP for the configured host and rejects other hosts. It forwards `/api/` to FastAPI unchanged and limits API requests to 64 KiB. JSON request bodies fit in the edge memory buffer, and Nginx avoids buffering API responses to temporary files. The API and proxy both disable response caching for API data, and the proxy disables API compression. Browser routes load the SPA shell with revalidation. Fingerprinted assets use a one-year cache and eligible public CSS, JavaScript and SVG can use gzip. Public requests for internal probe and documentation paths, static storage paths and misplaced secret files return 404. The Nginx probe is bound to its container loopback interface. [Nginx proxy buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_max_temp_file_size) · [Cache headers](https://nginx.org/en/docs/http/ngx_http_headers_module.html) · [Compression](https://nginx.org/en/docs/http/ngx_http_gzip_module.html)

Nginx retains structured access events with status, bytes and duration. Those events omit request paths, query strings and client addresses. Raw HTTP error diagnostics are discarded. Process and configuration diagnostics are available for startup troubleshooting. [Monitoring and operations](OPERATIONS.md#logs-and-support-references)

Staging and production require SMTP TLS, a configured mail credential, enforced reCAPTCHA and Redis rate-limit storage. Configure the signing key using a secret manager. The supported signing algorithm is HS256. Access-token lifetimes are bounded to 1?1,440 minutes and refresh-token lifetimes to 1?30 days. Unrecognized environment names fail startup.

The API container disables the duplicate Uvicorn access log. Use `X-Request-ID` to correlate edge and API events, and the response body's `error_id` to locate the accompanying application error. [Monitoring and operations](OPERATIONS.md)

#### Container runtime and Linux verification

Only Nginx publishes ports in the production model. The API joins the edge network for Nginx and outbound providers and the internal data network for PostgreSQL and Redis. PostgreSQL, Redis and the scheduler join only the internal network. PostgreSQL and Redis retain their named data volumes. The API and scheduler share one private writable certificate volume owned by UID `1000`. Use a freshly initialized volume or verify ownership and access before attaching an existing volume.

The API and scheduler run as `appuser` with no added privileges, all Linux capabilities dropped, a read-only root filesystem and a bounded `/tmp` tmpfs. Nginx uses its root master to load the TLS key and launches unprivileged workers. PostgreSQL and Redis use their official entrypoints to initialize volumes and run their service processes as unprivileged users. Production runs those services with `no-new-privileges` as well. The certificate volume is never mounted into Nginx.

PostgreSQL readiness waits for the TCP server. Redis has an authenticated health probe. A dedicated job runs production migrations. The API checks the revision before handing off to Uvicorn, whose startup checks database permissions and whose readiness probe checks PostgreSQL through the shared rate limiter. Nginx and the scheduler wait for the healthy API. Run one scheduler. It handles `SIGTERM` by shutting down APScheduler and closing the database pool. Its restart policy covers process exit. Monitor job outcomes and missing successes separately. Nginx drains on `SIGQUIT`. Compose grants up to 45 seconds to the API, scheduler and Nginx, 60 seconds to PostgreSQL and 30 seconds to Redis. [Scheduler and email signals](OPERATIONS.md#scheduler-and-email)

Run the following from the repository root on an isolated Linux Docker host with a working engine, Compose 2.24.4 or newer, and the reviewed Trivy binary and advisory database. Use a protected **synthetic** env file that follows the deployment reference with `LIFECONNECT_DOMAIN=phase6-check.example.test` and `LIFECONNECT_TLS_DIR` set to a dedicated absolute scratch path. Put a temporary certificate and key with that DNS name in `fullchain.pem` and `privkey.pem` there. Keep ports 80 and 443 free on this host. Use isolated provider settings and avoid sending notifications during this infrastructure check.

```sh
export LIFECONNECT_ENV_FILE=/absolute/path/to/protected-phase6-check.env
lc_phase6() {
  docker compose --project-name lifeconnect-phase6-check --env-file "$LIFECONNECT_ENV_FILE" \
    -f docker-compose.yml -f docker-compose.prod.yml "$@"
}
docker version
docker compose version
lc_phase6 config --quiet
(
  set -e
  lc_phase6 pull postgres redis
  lc_phase6 --profile migration build --pull api scheduler frontend migrate
  images=$(lc_phase6 --profile migration config --images)
  for image in $images; do
    docker image inspect "$image" --format '{{.Id}}'
    trivy image --image-src docker --scanners vuln --severity HIGH,CRITICAL \
      --ignore-unfixed=false --exit-code 1 "$image"
  done
)
```

Require the build and scan block to exit successfully before proceeding. It scans the API, scheduler, migration, frontend, PostgreSQL and Redis images. Start the disposable data services and follow the role provisioning above using `lc_phase6` in place of `lc_compose`. Apply the migrations and grants before starting the API. Record the platform, image IDs, immutable references and scanner database result. [Dependency and image management](supply-chain.md)

```sh
lc_phase6 up -d --no-build --wait --wait-timeout 180
lc_phase6 ps
lc_phase6 exec -T api python --version
lc_phase6 exec -T postgres postgres --version
lc_phase6 exec -T redis sh -ec 'REDISCLI_AUTH=$(cat /run/secrets/lifeconnect_redis_password) redis-cli -h 127.0.0.1 -e ping'
lc_phase6 exec -T frontend nginx -t
lc_phase6 exec -T api python -m alembic current
lc_phase6 exec -T api sh -ec 'test "$(id -u)" = 1000; test -w /code/app/static/images/certificates; test ! -w /code/app'
lc_phase6 exec -T scheduler sh -ec 'test "$(id -u)" = 1000; test -w /code/app/static/images/certificates; test ! -w /code/app'
curl --fail --cacert /absolute/path/to/test-tls/fullchain.pem \
  --resolve phase6-check.example.test:443:127.0.0.1 https://phase6-check.example.test/api/v1/health
lc_phase6 stop scheduler
lc_phase6 logs --tail 30 scheduler
lc_phase6 start scheduler
lc_phase6 ps
lc_phase6 down
```

Expect Python 3.11, PostgreSQL 16, `PONG`, Alembic revision `0017`, a healthy HTTPS response and the scheduler shutdown and database-close events. Use the actual scratch certificate path in the probe. Keep the verification volumes until any persistence or restore checks finish. Compose project names alone do not isolate this stack's fixed container names, subnet and host ports, so run the check on a dedicated host or VM.

### Sessions, passwords and accounts

Revision `0015` adds `donor_details.availability_paused` to keep explicit donor notification pauses separate from donation cooldowns. Apply the migration before deploying the matching API and frontend. Donor responses include this preference; clients still PATCH `is_available` to pause or resume, and matching retains its independent cooldown check. Pre-upgrade `is_available=false` rows cannot distinguish a pause from a cooldown: the migration preserves their existing state and initializes the new flag to false, retaining the old scheduled behavior until the donor saves an explicit preference. A downgrade drops that preference flag; preserve these choices before an operator-authorized rollback.

- **Logout and access tokens.** Logging out revokes the refresh token on the server (`POST /auth/logout` works
  without a valid access token). HTTPS deployments use the host-only `__Host-lc_refresh_token` cookie
  with Path=/, Secure, HttpOnly and SameSite=Strict. Development uses the auth-path cookie. On rollout,
  HTTPS users must sign in once to obtain the new cookie. Non-browser clients without an Origin must send
  `Content-Type: application/json` on cookie-bearing refresh and logout. Access tokens are held in browser memory.
  Login and refresh bind each new access token to its server-side session. Confirmed logout immediately
  invalidates that session's access and refresh tokens, including tokens issued before rotation.
  Access tokens issued before this rollout retain their existing expiry and account-level checks.
  If logout cannot be confirmed, the browser records a pending logout and retries before another login.
  Revocation takes effect once the server commits logout. The
  donor dashboard has a **Log out** button.
- **Revocation.** A successful password reset, and deactivating an admin or donor, revoke **all** of that account's
  refresh sessions. A refresh token can be spent only once even if two requests race (the second one revokes the
  chain, as for any reuse).
- **Passwords** are limited to 72 **bytes** (UTF-8), the most bcrypt can hash faithfully, so a password of 25
  emoji is too long. Choosing a password (registration and reset) also needs 8+ characters, an uppercase letter and
  a digit.
- **Email addresses** are compared case-insensitively and stored in lowercase. A unique index on `lower(email)`
  enforces this rule for donors (0008) and administrators (0013). Case collisions stop the upgrade for
  private review. In a restricted database session, group by lower(email) and filter for count(*) > 1
  in the affected account table. Resolve account ownership before retrying. Keep identifiers out of logs.
  A donor cannot register with an address an admin uses.
- **Support queries** belong to the signed-in donor who filed them (`query_table.donor_id`, migration `0007`).
  Queries filed anonymously, and every query that existed before that migration, have no owner: admins see them,
  `GET /queries/my-queries` does not.

### Background jobs

- Donor ages are recomputed from the date of birth every night, so the job is safe to run twice or late. Someone
  born on 29 February turns a year older on **1 March** in non-leap years.
- Jobs may start up to 6 hours late (container restart, deploy) and missed runs are coalesced into one.

### Running the tests

`python -m pytest -q` needs nothing but `pip install -r requirements.txt`. Two groups of tests only run against a
real PostgreSQL, because they exercise Postgres-specific behaviour (advisory locks, migrations). Point
`MIGRATION_TEST_DATABASE_URL` at an **empty throwaway** database, for example:

```bash
docker run -d --name lc-test-pg -e POSTGRES_PASSWORD=throwaway -e POSTGRES_DB=lc_test -p 127.0.0.1:55432:5432 postgres:16-alpine
MIGRATION_TEST_DATABASE_URL=postgresql+asyncpg://postgres:throwaway@127.0.0.1:55432/lc_test python -m pytest -q
```

### 3. Frontend Setup

1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```

2. Install Node dependencies:
   ```bash
   npm install
   ```

3. To use the Vite development proxy and keep API requests on the frontend origin, set this in `frontend/.env`:
   ```plaintext
   VITE_API_URL=
   ```
   For direct development access to FastAPI, set `VITE_API_URL=http://localhost:8000` in `.env.development.local` instead. API URL overrides are embedded at build time. A production build served through Nginx should leave the setting unset or explicitly empty in the production build environment.

4. Start the frontend development server:
   ```bash
   npm run dev
   ```
   The frontend will be available at `http://localhost:5173`.

## Working with Git

To keep your contributions organized, follow these steps:

1. **Create a branch**:
   ```bash
   git checkout -b feature/branch-name
   ```

2. **Commit your changes**:
   ```bash
   git add .
   git commit -m "Add your commit message here"
   ```

3. **Push the branch**:
   ```bash
   git push origin feature/branch-name
   ```

4. **Create a Pull Request** on GitHub.


### Certificate storage

Mount the same private certificate volume at `/code/app/static/images/certificates` in the API and scheduler. Keep it outside the web server's document root. The application user (UID 1000 in the image) needs create, link and unlink permissions. On Unix use mode 0700 for the directory. Existing volumes keep their prior permissions. Use a filesystem that supports same-directory hard links, atomic link creation and file sync. Verify these operations on a disposable volume of the intended storage class before rollout.

The backend ships the blank template at `app/static/images/certificate_templates/template1.png`. Keep it in sync with the frontend's blank copy. Generated files remain private. If the template is missing or unreadable the service produces a plain PNG. Without Pillow it produces UTF-8 text with the same donation details.

A new certificate appears in the admin API after its generation record commits. Revision `0017` reserves the operation and filename before rendering. A request-linked operation is identified by its donor/request pair, so edits to rendering details retain the original receipt until an explicit reissue. A certificate without a request is identified by donor, effective donation date and location. Successful email cleanup removes the file while retaining the receipt and delivery status. An authorized administrator can request an explicit reissue with a new UUID in `reissue_id`. Reuse that UUID when retrying the reissue. Reservations introduced by 0017 cover operations created after that upgrade. Historical audit records lack enough operation fields to reconstruct their original identity.

An interrupted render can resume at its reserved filename. A pending deletion immediately hides the file after commit. The scheduler retries physical removal failures. Investigate persistently pending entries before touching the volume, particularly files with unexpected links. Observe both generated output and scheduler cleanup during deployment verification.

Identical validated public blood requests within two minutes reuse the initial receipt and notification intent. The server serializes submissions at the hospital row until the transaction commits. Different details or submissions after that window create a new request. The reCAPTCHA token is excluded from duplicate identity.

Administrators can preview and download retained files in certificate management. Choose generation without email to review a file first. The management email action requires the original donor ID and uses the donor's registered address. Queueing acknowledges the application task. Relay acceptance is recorded in the restricted audit log and normally triggers file removal. Neither outcome confirms inbox delivery. If text exceeds the template fields, the service uses the plain layout with wrapped text.

For paired encrypted PostgreSQL and certificate backups, scheduled capture, isolated restoration and failed-deployment recovery, use the [disaster recovery runbook](DISASTER_RECOVERY.md).
