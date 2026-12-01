# Phase 6 task progress

## Git verification

**READY.** The current branch is `development`. The fetch and push origin URL is `https://github.com/Youth-Red-Cross-VEC/LifeConnect.git`. After fetching, `HEAD` and `origin/development` both resolved to `92e979d838d24dc9fb2208906821c3b14c8b7087` with zero commits ahead and behind. The index and tracked working tree were clean and there were no unmerged entries. The sole untracked file, `.claude/settings.local.json`, was already documented in the Phase 5 completion report and was excluded from Phase 6. Git warned about access to the workstation's global ignore file.

| Verification | Command and observed result |
| --- | --- |
| Fetch and branch | `git remote -v`, `git fetch --no-write-fetch-head origin`, `git status --porcelain=v2 --branch --untracked-files=all`, `git rev-parse HEAD origin/development`, `git rev-list --left-right --count HEAD...origin/development`, `git ls-files --unmerged`. The first fetch could not connect to GitHub on port 443 from the sandbox. The escalated retry succeeded. The unmerged listing was empty. |
| Phases 1–4 | `git merge-base --is-ancestor <commit> origin/development` exited 0 for Phase 1 `cf74a9c`, Phase 2 `efe4d16`, Phase 3 `0d0189d`, its integration commits `ed8d6df`, `3cb84ee`, `f376332`, and Phase 4 `8294120`. |
| Phase 5 push | `git ls-tree --name-only origin/development PHASE_5_COMPLETION_REPORT.md PHASE_5_TASK_PROGRESS.md` returned both reports. `git show origin/development:PHASE_5_COMPLETION_REPORT.md` supplied the expected paths and statuses. `git diff-tree -r --no-commit-id --name-status origin/development` supplied the committed changes. PowerShell `Compare-Object -CaseSensitive` returned zero mismatches for the 30 `M` and 8 `A` entries. |

## Task 1. Production environment configuration

**Status: PARTIAL.** Local settings acceptance, failure behavior and Compose model checks passed. Runtime acceptance on the Linux production topology remains pending.

### Baseline and findings

Reviewed the Phase 1–5 reports and available task logs, Phase 3 Git integration report, audit and cumulative backlog, plus application settings and consumers, Docker and Nginx configs, migrations, deployment scripts and recovery procedures. The application uses a React/Vite SPA served by Nginx, a FastAPI API with async SQLAlchemy/Alembic, PostgreSQL and Redis, and a dedicated scheduler. The Nginx edge forwards `/api/` through one trusted proxy address. API and scheduler share generated certificate storage in production. The recovery script pairs PostgreSQL dumps and certificate files. SMTP, reCAPTCHA and Maps are outbound services. The reported Phase 5 tests are prior evidence. The Task 1 pre-change selection independently recorded **88 passes, zero skips, 17 warnings**.

| Finding | Severity and disposition |
| --- | --- |
| Historical personal data, identity numbers and password hashes remain part of an unresolved incident. | **High, mandatory release blocker.** Escalated in the Task 1 update and recorded as `LC-001`. Incident containment needs owner authorization. |
| Deployed settings accepted unauthenticated Redis URIs, non-PostgreSQL URLs, incomplete provider settings and unvalidated API Host headers. Alembic passed percent-encoded URLs into ConfigParser unescaped. | **High for deployed credential and trust configuration, medium for operational failure.** Corrected locally. |
| `docker compose --env-file` supplied interpolation settings while the containers still loaded `.env`. The frontend build accepted a placeholder public key. The setup table documented an obsolete donation cooldown setting and the backend template duplicated two rate limits. | **Medium.** Added explicit runtime file selection, a deployed frontend key check and corrected documentation. |
| The bundled PostgreSQL bootstrap role is also used for runtime and migration. | **High, mandatory release gate.** Recorded as `LC-027` for Task 4. |

### Changes and security implications

- Staging and production reject invalid hostnames, unauthenticated Redis, missing or insecure database credentials, unusable provider settings and unsafe debug settings during application construction. Both use an exact API Host allowlist. Production Compose pins docs off and retains the one trusted Nginx forwarding address. Existing JWT, session origin and `__Host-` cookie policies were preserved.
- The API health probe uses the configured Host on loopback. The production frontend stays same-origin and requires a public reCAPTCHA site key at build time. Provider key pairing and connectivity need the corresponding service checks. Development remains usable with relaxed provider settings and a single-process limiter.
- Alembic now preserves percent-encoded credentials and accepts the same PostgreSQL URL alias as the application. An explicitly selected Compose env file can supply both interpolation and container runtime settings. The setup guide documents separate deployment credentials and secret generation, custody and rotation.
- Modified `.env.example`, `Dockerfile`, `app/config.py`, `app/main.py`, `docker-compose.yml`, `docker-compose.prod.yml`, `docs/setup.md`, `frontend/Dockerfile`, `migrations/env.py`, `tests/test_config_validation.py`, `tests/test_deploy_config.py`, `tests/test_phase2_runtime_security.py`, and `tests/test_rate_limit_config.py`. Added `FINAL_REMEDIATION_BACKLOG.md` and this report. Verification harness files and builds are under ignored `venv/phase6-task1/`.

### Verification and command record

Backend checks ran with the project venv on Windows Python 3.14.5. The working directory was `venv/phase6-task1` with the repository on `PYTHONPATH`, `PYTHONDONTWRITEBYTECODE=1`, and synthetic database, Maps and SMTP settings. This avoided the existing workstation `.env` in the settings checks.

```powershell
../Scripts/python.exe -m pytest -p no:cacheprovider ../../tests/test_config_validation.py ../../tests/test_env_example.py ../../tests/test_deploy_config.py ../../tests/test_docs_consistency.py ../../tests/test_rate_limit_config.py ../../tests/test_phase2_runtime_security.py ../../tests/test_session_origin.py ../../tests/test_recaptcha_enforcement.py --tb=short --show-capture=no
../Scripts/python.exe -m pytest -p no:cacheprovider ../../tests/test_config_validation.py ../../tests/test_env_example.py ../../tests/test_deploy_config.py ../../tests/test_docs_consistency.py ../../tests/test_rate_limit_config.py ../../tests/test_phase2_runtime_security.py ../../tests/test_session_origin.py ../../tests/test_recaptcha_enforcement.py ../../tests/test_health.py ../../tests/test_docker_context.py ../../tests/test_domain_validation.py ../../tests/test_security_regressions.py ../../tests/test_backend_reliability.py ../../tests/test_mail_delivery.py ../../tests/test_redis_requirement.py --basetemp=pytest-task1-verified --tb=short --show-capture=no
```

The baseline command passed in 26.36 seconds. The first expanded run used pytest's default temp location and reported 251 passes and four fixture setup errors (`WinError 5` on the default temp directory). The expanded command above used a workspace-local `--basetemp` and returned **255 passes, zero skips, 89 warnings in 39.84 seconds**. Existing warning categories include Pydantic APIs and Python/SlowAPI deprecations. The selection covers settings, proxy policy, cookies, CORS, provider failure behavior, health and synthetic SMTP. It includes a disposable SMTP test.

| Check | Command and observed result |
| --- | --- |
| Compose 5.7.0 | `docker compose --env-file $env:LIFECONNECT_ENV_FILE -f docker-compose.yml config --quiet`. Repeated with `-f docker-compose.dev.yml` and `-f docker-compose.prod.yml`. All three exited 0. The synthetic runtime path was selected with `LIFECONNECT_ENV_FILE`. The production invocation repeated with `config --format json` captured output in memory and checked the API/scheduler profile, selected provider settings, API flags and domain, Nginx trust address, and frontend build arguments. Assertions passed. |
| Staging and production configuration | `../Scripts/python.exe -c 'from app.main import app; assert app.openapi_url is None; print(app.title)'` with each `APP_ENV` and synthetic deployed settings. Both imports passed. Replacing `MAIL_PASSWORD` with `CHANGE_ME` made import fail with a redacted validation message. These imports exercised settings and application construction without opening database or Redis connections. |
| Alembic | `../Scripts/python.exe -m alembic -c alembic-task1.ini heads` returned `0015 (head)`. `../Scripts/python.exe -m alembic -c alembic-task1.ini upgrade 0001 --sql` compiled offline PostgreSQL SQL with a percent-encoded synthetic credential. The first attempts referenced the root INI from scratch and failed because `script_location` was relative. The passing commands used a disposable INI copy pointing to the repository migrations. |
| Frontend | `npm.cmd test` returned **61 passes, zero skips** and `npm.cmd run lint` exited 0 in `frontend`. `node --input-type=module` invoked `build({ envFile: false, build: { outDir: '../venv/phase6-task1/frontend-dist', emptyOutDir: true } })` with an empty `VITE_API_URL` and synthetic public site key. Vite built 126 modules in 9.73 seconds. The 557.27 kB main chunk triggered the existing size warning. The emitted JS contained the same-origin API path and public site key. The checked localhost API URL and synthetic SMTP, JWT and reCAPTCHA server values were absent. |
| Static checks | `venv/Scripts/python.exe -m ruff check --no-cache --select E9,F63,F7,F82 app/config.py app/main.py migrations/env.py tests/test_config_validation.py tests/test_deploy_config.py tests/test_phase2_runtime_security.py tests/test_rate_limit_config.py` passed. `git diff --check` initially found a trailing empty line in `.env.example`. The line was removed and the rerun passed. `git check-ignore .env.production .env.staging frontend/.env.production venv/phase6-task1/synthetic.env` confirmed all four paths are ignored. |
| Docker engine | `docker version` showed the 29.9.3 client and failed to open `//./pipe/docker_engine`. `Get-Service -Name '*docker*'` showed `com.docker.service` stopped. Docker builds, image scans and container startup remain blocked. |
| WSL2 | Sandbox `wsl.exe --status` and `wsl.exe --list --verbose` returned `E_ACCESSDENIED`. Escalated listing showed `kali-linux`, stopped, WSL2. Escalated `wsl.exe -d kali-linux --exec /bin/true` failed with `Wsl/Service/CreateInstance/CreateVm/HCS/HCS_E_HYPERV_NOT_INSTALLED`. |

### Remaining verification and approvals

Production-equivalent Compose startup, Linux container probe behavior, PostgreSQL 16 migration and least-privilege roles, authenticated Redis, Nginx/TLS and provider checks are pending. A compatible Linux host can repeat `config --quiet`, build and start the isolated stack, then check `nginx -t` and the health endpoint using the commands in the setup guide. Approval is required before any remote deployment or real DNS, firewall, certificate, provider or incident-response action. [Setup and deployment guide](docs/setup.md) · [Cumulative backlog](FINAL_REMEDIATION_BACKLOG.md)

The branch remained `development` with zero divergence, an empty index and no merge conflicts. Phase 6 Task 1 changes are local and uncommitted. No branch was created and no commit, push, remote workflow or deployment was performed. The run paused for Task 2 approval. **Production release decision remained NO-GO.**

## Task 2. Docker and production Linux environment

**Status: PARTIAL.** Compose model checks passed. Final image builds, image scans and integrated container startup remain blocked by the local Docker engine.

### Baseline, findings and changes

Task 2 started after explicit approval. Git remained on `development` with the Task 1 work local and an empty index. The initial focused Windows run returned **117 passed, 1 skipped, 17 warnings**. The skip was the scheduler advisory-lock case requiring a disposable PostgreSQL database.

| Finding | Severity and action |
| --- | --- |
| The API shell did not hand over signals after migrations. The dedicated scheduler waited without handling Linux `SIGTERM` and could exit successfully when disabled. | **Medium.** The API now uses `exec` after successful migrations and has a 30-second Uvicorn shutdown timeout inside its 45-second container grace period. The scheduler handles termination, closes the database pool and exits with an error when disabled. The production override enables the dedicated process explicitly. |
| Application code was writable by the container user. The scheduler shared the edge network despite requiring only database and certificate access. | **Medium hardening gap.** The production Python services use non-root `appuser`, a read-only root filesystem, a bounded `/tmp` tmpfs, `no-new-privileges` and no Linux capabilities. Only the certificate volume is writable persistent storage. The scheduler joins only the internal data network. |
| The PostgreSQL readiness check could accept the bootstrap Unix socket before the TCP service was ready. Development port bindings could survive if the overlays were combined. | **Medium.** The health probe uses loopback TCP with the configured user and database. Production explicitly removes API and PostgreSQL port publications when its overlay follows development. Redis uses its authenticated probe and a private network. |
| Image inputs used mutable tags, and the Python Dockerfile did not declare operating-system timezone data. | **Medium.** Added digest-reference overrides for Python, Node, Nginx, PostgreSQL and Redis and added `tzdata` to the runtime. Published release artifacts and package resolution still require recording and scanning. See `LC-029`. |
| Limited same-host staging isolation and privileged engine users' access to Redis configuration remain open. | Tracked as `LC-030` and `LC-010`. Docker metadata is restricted to trusted operators. Staging isolation and Redis secret provisioning are pending their respective tasks. |

The PostgreSQL and Redis entrypoints retain their volume initialization and user switching. Nginx retains the root master needed to load the restricted TLS key and runs unprivileged workers. Its stop signal is `SIGQUIT`. All five production services have restart and shutdown grace policies. The scheduler's process lifecycle and its scheduled job health have separate verification needs. The shared certificate volume and initial ownership are documented for Linux validation.

Task 2 changed `.env.example`, `Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `docker-compose.prod.yml`, `app/scheduler_worker.py`, `tests/test_deploy_config.py`, `tests/test_scheduler.py`, `docs/setup.md`, `docs/supply-chain.md`, `FINAL_REMEDIATION_BACKLOG.md` and this progress report. Task 1 changes remain local alongside these changes.

### Command record and results

The Windows pytest selection ran from `venv/phase6-task2` with the project on `PYTHONPATH`, synthetic configuration and a workspace-local temp directory. The invocation below used `--basetemp=pytest-baseline` at entry and `--basetemp=pytest-final` for the first post-change run.

```powershell
../Scripts/python.exe -m pytest -q -p no:cacheprovider ../../tests/test_deploy_config.py ../../tests/test_docker_context.py ../../tests/test_domain_validation.py ../../tests/test_supply_chain.py ../../tests/test_scheduler.py ../../tests/test_health.py --basetemp=pytest-task2-final --tb=short --show-capture=no
```

The final Windows rerun returned **119 passes, 2 skips, 17 warnings in 17.09 seconds**. Its skip conditions were POSIX signals and the disposable PostgreSQL advisory-lock case. Existing Pydantic and SlowAPI deprecation warnings remain.

| Check | Command and observed result |
| --- | --- |
| Docker Desktop | `docker version`, `docker context ls`, and `Get-Service -Name '*docker*'`. The sandboxed client failed on the default `//./pipe/docker_engine` and couldn't read Docker context metadata. The escalated check found the selected `desktop-linux` context, whose `//./pipe/dockerDesktopLinuxEngine` was absent. The Docker Desktop service was stopped. Task 1's WSL2 probe also confirmed `HCS_E_HYPERV_NOT_INSTALLED`. |
| Compose models | `docker compose --env-file $env:LIFECONNECT_ENV_FILE -f docker-compose.yml config --quiet`, repeated with the development and production overlays. All passed. The selected runtime file contained the Task 1 synthetic settings. |
| Production model assertions | `docker compose --env-file $env:LIFECONNECT_ENV_FILE -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.prod.yml config --format json`. Validated Python confinement, volumes, service network separation, health dependencies, scheduler flags, proxy address, database/Redis probes and private ports. All five synthetic digest overrides appeared in their intended locations. The rendered environment was handled in memory. Digest resolution and image contents need an engine. |
| Build inputs | `docker compose --project-name lifeconnect-phase6-check --env-file $env:LIFECONNECT_ENV_FILE -f docker-compose.yml -f docker-compose.prod.yml build --print api scheduler frontend` exited 0. It printed the three expected Bake targets and tags despite emitting `No services to build`. The same prefix with `config --images` returned the three build tags plus `postgres:16-alpine` and `redis:7.4-alpine`. This verified the build model. |
| Scheduler database lock | `venv/Scripts/python.exe venv/phase6-task2/postgres_lock_check.py` provisioned a synthetic cluster bound to loopback and ran `tests/test_scheduler.py::test_second_instance_cannot_take_the_same_job_lock`. The sandbox blocked `pg_ctl` with Windows restricted-token errors 87 and 3. The approved retry used PostgreSQL **18.4**, returned **1 pass, 17 warnings in 1.56 seconds**, and shut down the cluster. |
| Offline Linux focused suite | `venv/Scripts/python.exe venv/phase6-task2/linux_check.py` booted a cached Alpine guest with networking disabled, a non-root test user and a read-only checkout. The first boot hit an IO-APIC kernel panic. The single-CPU `noapic` retry booted Linux `6.18.60-0-virt` and Python `3.11.18`. It returned **80 passed, 1 failed, 1 skipped, 4 warnings in 98.70 seconds**. The scheduler subprocess did not log readiness before the original 30-second bound. PostgreSQL integration was skipped in the guest. The startup allowance was raised for emulated cold starts and the shutdown allowance stayed at 15 seconds. |
| Offline Linux SIGTERM rerun | Additional full guest runs with virtual entropy and Q35 still returned 80 passes, 1 readiness failure and 1 database skip with the original bound. `venv/Scripts/python.exe venv/phase6-task2/linux_check.py --q35 --signal-only` selected `tests/test_scheduler.py::test_dedicated_worker_shuts_down_cleanly_on_sigterm` after the startup-bound change. It returned **1 pass, 4 warnings in 79.26 seconds** on Alpine/Python 3.11.18. The separate scheduler process logged startup, handled a real `SIGTERM`, logged scheduler shutdown and database disposal, and exited 0 within the test's shutdown window. Evidence is in `venv/phase6-task2/linux-vhw632yd/guest-log.txt`. |
| Static and Git review | `venv/Scripts/python.exe -m ruff check --no-cache --select E9,F63,F7,F82 app/scheduler_worker.py tests/test_scheduler.py tests/test_deploy_config.py`, `git diff --check` and `git diff --cached --quiet` passed. Git warned about Windows line endings and the inaccessible global ignore file. |

### Remaining verification and approval

Verify Docker image builds, high and critical vulnerability scans, installed packages, container UID and capability settings, first-start volume ownership, network access, effective health probes, PostgreSQL 16 migration and runtime shutdown on an isolated Linux host. Exact commands are in the setup guide. The local PostgreSQL 18 installation does not supply PostgreSQL 16 evidence. No hosted CI or remote deployment was triggered. [Linux verification procedure](docs/setup.md#container-runtime-and-linux-verification) · [Backlog](FINAL_REMEDIATION_BACKLOG.md)

`git branch --show-current` returned `development`. `git rev-parse HEAD origin/development` returned `92e979d838d24dc9fb2208906821c3b14c8b7087` for both refs. `git rev-list --left-right --count HEAD...origin/development` returned `0 0`. The index has no staged changes and the unmerged listing is empty. No branch, commit, push or history change was made. **Task 3 awaits explicit approval. Production release decision remains NO-GO.**

## Task 3. Nginx, domain, DNS and HTTPS

**Status: PARTIAL.** Nginx configuration and loopback TLS, routing and browser checks passed. Public DNS, CA chain, DNS-01 issuance and renewal, and Docker ingress remain unverified.

### Baseline, findings and changes

Task 3 started after explicit approval on `development`. Reviewed Nginx's default and production servers, upstream and site includes, Docker template selection, TLS mount, API request limits and forwarded-host controls, security headers, and frontend routes and assets. Baseline loopback Nginx passed syntax with an adapted production template. It returned 308 for an unknown HTTP hostname, 200 SPA HTML at the public `/healthz` path, and no explicit cache policy on SPA HTML. It forwarded 65,537 bytes to a synthetic upstream, while the FastAPI limit remained 65,536 bytes. Fingerprinted JavaScript was uncompressed.

| Finding | Severity and action |
| --- | --- |
| Unknown HTTP hosts were redirected, and missing internal and asset paths could resolve to the SPA. | **Medium.** Only the configured HTTP host receives a 308. Unknown HTTP hosts and mismatched HTTPS Host values receive 421. The TLS default rejects unknown SNI. Public probe, documentation and internal storage paths, dot files and key/certificate file extensions return 404. Missing static images and build assets also return 404. |
| Nginx allowed larger API requests than FastAPI and could spill accepted request bodies to temporary files. | **Medium.** Set the limit and request memory buffer to the same 64 KiB as FastAPI. Disabled API response temp files and API compression. Added explicit response caching policy and client and upstream timeouts. |
| SPA HTML lacked a revalidation policy, and Vite assets were served without gzip. | **Low.** Unversioned public files revalidate. Fingerprinted assets keep their one-year cache and eligible build assets use gzip with `Vary`. SPA fallback, same-origin `/api/`, pinned forwarding trust, CSP, HSTS and frame protections retain their intended behavior. |
| Native Nginx error logs include a rejected request's query string. | **Medium.** Confirmed with a synthetic marker. The access log omitted it. Captured as `LC-031` for Task 7. The setup guide records restricted access and retention expectations. |

Updated `frontend/nginx-production.conf.template`, `frontend/nginx-upstream.conf`, `frontend/nginx-site.conf`, `tests/test_deploy_config.py`, `tests/browser_https_session.py`, `docs/setup.md`, `FINAL_REMEDIATION_BACKLOG.md` and this report. The setup guide now covers DNS A, AAAA and CAA verification, firewall policy and Docker forwarding, DNS-01 issuance and scheduled renewal, mounted key permissions, deploy-hook validation and rollback. The public certificate and donor certificate data paths remain separate. The Nginx worker checks its loopback probe while user-facing API health remains `/api/v1/health`.

### Command record and results

| Check | Command and observed result |
| --- | --- |
| Tools and baseline | `nginx.exe -v` reported `1.30.7` and `openssl.exe version` reported `3.5.7`. `venv/Scripts/python.exe venv/phase6-task3/nginx_probe.py baseline` used an untouched copy of the edge config. The first scratch probe shadowed Python's `http` module with a port variable. The corrected probe exited 0 and recorded the baseline above. |
| Production template and TLS | `venv/Scripts/python.exe venv/phase6-task3/nginx_probe.py final` ran native `nginx -t`. The fixture substituted loopback ports, paths and upstream for Docker DNS. It verified configured-host 308 with path and query preservation, unknown hosts, trusted TLS 1.2 and 1.3 with hostname and temporary CA verification, public route isolation, inherited CSP/HSTS, SPA caching, asset gzip, safe forwarding and API no-store policy. Requests of 65,536 bytes reached the synthetic upstream, and 65,537-byte requests returned 413 at the edge. The internal probe returned 204 on loopback. |
| Native certificate reload | The initial complete template served HTTPS but its reload failed on Windows `MapViewOfFileEx` for the `lifeconnect_api` shared zone. The rerun validated syntax with the shared zones, then omitted the upstream and TLS cache zones only in the Windows fixture. It rejected a deliberately mismatched temporary key and certificate, continued serving serial 6101, and served serial 6102 after a validated reload with the matching pair. The final fixture exited 0. Evidence is in `venv/phase6-task3/final-awcbsotx/`. |
| Development HTTP | `venv/Scripts/python.exe venv/phase6-task3/nginx_probe.py dev` validated syntax and routing on loopback. SPA responses revalidated, same-origin requests reached the test API, the public probe path returned 404, and HTTP omitted HSTS. |
| Domain guard | `sh -n frontend/nginx-validate-domain.sh` passed. Running the script with production template selection accepted `edge.phase6.example.test` and rejected a URL-shaped value with exit 1. |
| Production Compose parsing | `docker compose --env-file $env:LIFECONNECT_ENV_FILE -f docker-compose.yml -f docker-compose.prod.yml config --quiet` exited 0 with the Task 1 synthetic env file. Container DNS and the live network were outside this check. |
| Fresh frontend bundle | `node --input-type=module` called `build({envFile: false, build: {outDir: '../venv/phase6-task3/frontend-dist', emptyOutDir: true}})` from `frontend`, with empty `VITE_API_URL` and `VITE_RECAPTCHA_SITE_KEY`. Built 126 modules in 4.32 seconds with the existing main bundle size warning. |
| Chromium HTTPS journey | `venv/Scripts/python.exe venv/phase5_task3_https.py` used `PYTHONPATH=venv`, the fresh Task 3 bundle through `LC_PHASE5_FRONTEND_BUILD`, a loopback Maps address and disposable SQLite identities. The final run returned **1 pass, 17 warnings in 7.28 seconds**. It exercised React navigation and reload, CSP and SPA revalidation, authentication, Secure refresh cookie rotation and logout, origin rejection, protected certificate download and API no-store. Browser TLS verification was bypassed for that fixture's temporary certificate. The native probe separately verified trust and hostname. |
| Python and whitespace | `venv/Scripts/python.exe -m ruff check --no-cache --select E9,F63,F7,F82 tests/test_deploy_config.py tests/browser_https_session.py` and `git diff --check` passed, with known Git line-ending notices. |

The final focused backend command ran from `venv/phase6-task3`, using the repository on `PYTHONPATH`, synthetic settings and a workspace-local temp directory. The pre-change pytest invocation was started but its aggregate was not captured. The recorded pre-change comparison uses the native fixture above.

```powershell
../Scripts/python.exe -m pytest -q -p no:cacheprovider ../../tests/test_deploy_config.py ../../tests/test_api_limits.py ../../tests/test_session_origin.py ../../tests/test_health.py --basetemp=pytest-task3-confirmed --tb=short --show-capture=no
```

Final result **47 passed, zero skips, 17 warnings in 11.14 seconds**. The prior post-change run with `--basetemp=pytest-task3-final` returned 47 passes before the buffering change.

### Remaining verification and approval

Verify Linux Compose startup and embedded DNS, the shared zones during Nginx reload, approved external DNS resolution, IPv4 and any published IPv6 routes, valid public CA trust, authorized renewal and Docker-aware firewall policy. The local fixture used a temporary certificate for a reserved hostname. No records, firewalls or real certificates were changed. The historical privacy incident remains a mandatory release blocker. [DNS, TLS and firewall procedures](docs/setup.md#domain-dns-and-inbound-access) · [Cumulative backlog](FINAL_REMEDIATION_BACKLOG.md)

The branch remained `development` at `92e979d838d24dc9fb2208906821c3b14c8b7087`, synchronized with `origin/development`, with no staged changes or conflicts. All changes remain local. **Task 4 awaits explicit approval. Production release decision remains NO-GO.**

## Task 4. PostgreSQL, Redis and external providers

**Status: PARTIAL.** Local service integration and production Compose configuration are covered. PostgreSQL 16, the deployed Linux services and real provider accounts require further verification.

### Baseline, findings and changes

Task 4 began after explicit approval on `development`. Reviewed the Alembic chain and preflights, PostgreSQL role scope, transaction and pool handling, Redis authentication/persistence/limits, and SMTP, reCAPTCHA and Maps clients and tests. The initial focused suite returned **120 passed, zero skipped, 17 warnings in 13.18 seconds**, including native Redis fixture coverage.

| Finding | Severity and action |
| --- | --- |
| The API and scheduler used the PostgreSQL bootstrap login and the API ran DDL at startup. | **High release gate.** The production overlay gives runtime and migration services separate env files. The one-shot job uses a database-only URL. The API verifies that the head is applied and deployed processes reject elevated PostgreSQL runtime privileges. The SQL grants procedure permits application DML and read-only migration metadata. |
| Redis credentials appeared in server arguments, and Redis had no explicit quota-store memory policy. | **High for deployed credential handling, medium for capacity.** The Redis server now reads a protected mounted secret, writes its config on tmpfs, keeps its official unprivileged runtime, and uses authenticated health checks. Set an initial 128 MiB limit with `noeviction`, AOF and once-per-second fsync. The limit needs staging sizing. |
| The deployed reCAPTCHA verifier accepted provider success without checking the hostname. | **Medium.** Staging and production now require exact hostname match after score and action checks. |
| SMTP relay validation and batch deadlines needed a clear contract. | **Medium reliability.** Made SMTP certificate validation explicit and bounded batch connection/authentication and QUIT. Existing single-send connection retry and ambiguous-delivery handling are preserved. |
| Maps uses the legacy Distance Matrix endpoint. Current routes do not call the helper. | **Provider verification gap.** Documented egress-IP and API restrictions, entitlement, quota and the existing timeout and fail-safe response. |

Task 4 modified `.env.example`, `.gitignore`, `app/config.py`, `app/core/database.py`, `app/core/recaptcha.py`, `app/main.py`, `app/scheduler_worker.py`, `app/services/email_service.py`, `docker-compose.prod.yml`, `docs/setup.md`, `migrations/env.py`, `tests/test_backend_reliability.py`, `tests/test_deploy_config.py`, `tests/test_mail_delivery.py`, `tests/test_redis_reliability.py`, `FINAL_REMEDIATION_BACKLOG.md` and this report. Added `scripts/grant_database_runtime.sql` and `scripts/redis-start.sh`. The targeted `.gitignore` exception exposes only the safe grants script to Git. Local harnesses and fixtures are ignored under `venv/phase6-task4/`.

### Verification and command record

Backend regression commands used the project venv, a scratch working directory, synthetic settings and a locally cached Redis 7.4.11 executable supplied as `LC_REDIS_TEST_SERVER`. The baseline invocation used `--basetemp=pytest-baseline`.

```powershell
../Scripts/python.exe -m pytest -q -p no:cacheprovider ../../tests/test_redis_reliability.py ../../tests/test_redis_requirement.py ../../tests/test_rate_limit_config.py ../../tests/test_backend_reliability.py ../../tests/test_mail_delivery.py ../../tests/test_recaptcha_enforcement.py ../../tests/test_deploy_config.py ../../tests/test_config_validation.py --basetemp=pytest-task4-final --tb=short --show-capture=no
```

Final result **123 passed, zero skipped, 16 warnings in 41.85 seconds**. The suite exercised Redis authentication, independent worker pools, shared IP and account limits, restart with preserved AOF counters, fail-closed outage and memory pressure, and recovery. It exercised provider failure and MIME/status behavior with native disposable SMTP and mock provider responses. Setting validation uses the modern Pydantic settings config, removing one existing warning. Remaining warnings are Pydantic and SlowAPI deprecations.

| Check | Command and observed result |
| --- | --- |
| Production Compose | `docker compose --env-file $env:LIFECONNECT_ENV_FILE -f docker-compose.yml -f docker-compose.prod.yml config --quiet` and the same files with `--profile migration config --format json` passed with distinct synthetic files. The in-memory projection showed only the runtime role in API and scheduler, only a migration URL in the migration job, and no Redis server password in its Compose command or environment. The Redis health probe references the mounted secret. |
| Build model and migration history | `docker compose --project-name lifeconnect-phase6-check --env-file $env:LIFECONNECT_ENV_FILE --profile migration -f docker-compose.yml -f docker-compose.prod.yml build --print api scheduler migrate frontend` emitted four expected targets despite the CLI warning `No services to build`. `venv/Scripts/python.exe -m alembic heads` returned `0015 (head)` and `-m alembic history` showed one chain from `0001` to `0015`. |
| PostgreSQL runtime roles and pool | `venv/Scripts/python.exe venv/phase6-task4/postgres_check.py` checked an authenticated loopback PostgreSQL **18.4** cluster. The startup gate rejected an unmigrated database. Database-only Alembic credentials initialized the schema and the migration role passed `alembic check`. After applying `scripts/grant_database_runtime.sql`, the runtime role passed `current --check-heads` and the startup privilege query. Bootstrap and migration logins were rejected. Application DML, rollback, denial of DDL, truncation and version writes, pool exhaustion and pre-ping reconnect after a terminated connection passed. |
| Redis startup logic | `sh -n scripts/redis-start.sh` and `venv/Scripts/python.exe venv/phase6-task4/redis_script_check.py` passed. The Windows fixture substituted scratch paths and stubbed Linux ownership/entrypoint execution. It rejected invalid password files and checked AOF and memory options and a config-only command argument. The Linux mount and official entrypoint remain unverified locally. |
| Authenticated SMTP | `venv/Scripts/python.exe venv/phase6-task4/smtp_check.py` passed against a disposable loopback relay. Verified STARTTLS with a temporary trusted CA, authenticated single and batch acceptance, AUTH refusal and untrusted-certificate rejection. The test used synthetic recipients and did not contact an external relay. |
| Static review | Focused `ruff check --no-cache --select E9,F63,F7,F82` passed for the changed Python files. `git diff --check` initially found a CR on the new `.gitignore` entry. Preserving the line ending used in that section resolved it. |

The first native PostgreSQL launcher waited on inherited Windows output handles even after `pg_ctl` started the cluster. Stopped that exact fixture with `pg_ctl -D D:/LifeConnect/venv/phase6-task4/postgres-3emza73s/pg -m fast -w stop`, then reran with direct console output. Further fixture retries corrected Windows' representation of Alembic's nonzero preflight exit and used the ORM to populate the synthetic hospital's required timestamp. These were local harness issues. Earlier fixtures were stopped.

The final PostgreSQL launcher also ran the following repository tests from the isolated working directory. It used separate disposable database URLs for migration and transaction cases, and SQLite where the suite defines that variant.

```powershell
python -m pytest -q -ra -p no:cacheprovider --basetemp <disposable-path> --tb=short --show-capture=no tests/test_migrations.py tests/test_email_migration.py tests/test_donor_availability_migration.py tests/test_upgrade_from_0004.py tests/test_schema_integrity.py tests/test_transaction_invariants.py tests/test_scheduler.py tests/test_commit_before_response.py
```

Observed **41 passed, 1 skipped, 16 warnings in 394.61 seconds**. The Windows skip was the POSIX scheduler signal test, previously exercised on offline Alpine for Task 2. The selection covered clean initialization, populated `0004` and `0014` upgrades, downgrade/reapply and schema drift checks, collision and constraint preflights, concurrent operations and rollback, and commit-before-response semantics. The launcher stopped the cluster and exited 0. The native log is `venv/phase6-task4/postgres-wn_zwsi4/pytest.log`.

### Remaining verification and approval

`docker version` and `docker --host npipe:////./pipe/dockerDesktopLinuxEngine version` could not connect to their respective local pipes. Only PostgreSQL 18 was installed locally. PostgreSQL 16 deployment, existing production object-ownership conversion, the Redis entrypoint and secret ownership in Linux containers, representative capacity, and the real SMTP, reCAPTCHA and Maps providers remain unverified. Repeat the rehearsed operations on isolated PostgreSQL 16 and Redis with approved provider sandbox accounts. Do not reuse the synthetic configuration. [PostgreSQL provisioning and provider procedures](docs/setup.md#postgresql-provisioning-and-migration) · [Cumulative backlog](FINAL_REMEDIATION_BACKLOG.md)

No live data, credentials, providers or infrastructure were modified. `development` and `origin/development` remain synchronized at `92e979d838d24dc9fb2208906821c3b14c8b7087`. The index is empty and there are no conflicts. No branch, commit, push or CI workflow run was created. **Task 5 awaits explicit approval. Production release decision remains NO-GO.**

## Task 5. Staging deployment preparation

**Status: PARTIAL.** The staging overlay and setup procedure are ready for an isolated Linux verification. Local Compose model, backend and mail sink checks passed. Full Linux Compose startup is still blocked on this host.

### Baseline, findings and changes

Task 5 began after explicit approval on `development`. The baseline had no staging overlay. Composing a second copy of the production files risked conflicting container names, edge subnet and ports. The staging profile had production safeguards, but there was no isolated mail sink or explicit staging fixture command. The focused baseline recorded **118 passed, zero skipped, 16 warnings in 76.76 seconds**.

- **Medium isolation gap.** Added `docker-compose.staging.yml` as an overlay after production. It selects `lifeconnect-staging`, distinct state volumes and edge subnet, a matching pinned Nginx address and loopback HTTPS on port `8443` by default. PostgreSQL and Redis targets are pinned to staging services. The migration profile refuses a database URL outside its internal staging target. The overlay preserves production-compatible database roles, certificate volume, scheduler and reCAPTCHA enforcement.
- **High prerequisite for staging notifications.** The overlay pins SMTP to internal Mailpit over authenticated STARTTLS with a dedicated CA. Mailpit accepts only reserved `example.com` recipients, has no published ports or relay configuration, and is attached only to the internal mail network. It retains a bounded temporary inbox. These configuration controls and native acceptance/denial results are distinct from Docker isolation verification.
- **Medium fixture issue.** The loader now requires both the staging profile and explicit `--staging`, the staging database name and restricted runtime role, and absence of donor/admin accounts. The staging checks serialize the seed using PostgreSQL locks. Production fixture loads are rejected before connecting. Existing development fixture behavior is preserved.
- Added `docs/STAGING.md` covering separate secrets, staged PostgreSQL roles, migration and grants, Nginx TLS, Mailpit CA and key permissions, startup and health, synthetic seed, provider limits and shutdown that retains the application volumes. The reCAPTCHA gate remains enforced. Health-only synthetic keys cannot establish real challenge success.

Task 5 added `docker-compose.staging.yml` and `docs/STAGING.md`. Modified `.env.example`, `app/config.py`, `app/services/email_service.py`, `migrations/env.py`, `scripts/load_dev_data.py`, `tests/test_backend_reliability.py`, `tests/test_deploy_config.py`, `tests/test_load_dev_data.py`, `docs/setup.md`, `FINAL_REMEDIATION_BACKLOG.md` and this report. Local tooling and synthetic configuration are under ignored `venv/phase6-task5/`.

### Verification and command record

```powershell
../Scripts/python.exe -m pytest -q -p no:cacheprovider ../../tests/test_config_validation.py ../../tests/test_deploy_config.py ../../tests/test_load_dev_data.py ../../tests/test_seed_data.py ../../tests/test_mail_delivery.py ../../tests/test_backend_reliability.py --basetemp=pytest-task5-final --tb=short --show-capture=no
```

The command ran from `venv/phase6-task5` with the repository on `PYTHONPATH` and synthetic settings. The baseline used `--basetemp=pytest-baseline`. The final run recorded **124 passed, zero skipped, 16 warnings in 81.14 seconds**.

| Check | Command and observed result |
| --- | --- |
| Compose | `docker compose --env-file $env:LIFECONNECT_ENV_FILE -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.staging.yml config --quiet` passed. The same files with `--profile migration config --format json` were checked in memory. The model had distinct state volumes, only a loopback HTTPS port, and an internal mail network without relay configuration. App target overrides ignored intentionally unrelated synthetic database, Redis and SMTP values in the app env file. Production parsed separately with its own synthetic env file. |
| Mailpit download and native test | `curl.exe --fail --silent --show-error --location --max-time 90 --output venv/phase6-task5/mailpit-v1.34.0.zip https://github.com/axllent/mailpit/releases/download/v1.34.0/mailpit-windows-amd64.zip` required an approved network retry. `Get-FileHash -Algorithm SHA256` matched `8f080d41374bf22686606374a0a483c8563c1bf29ae078179792392ff8c911d7`, and Python `ZipFile` extracted only `mailpit.exe`. Its `version` command printed v1.34.0 and exited 1 when its optional release check lost network access. The runtime fixture disabled the version check. `venv/Scripts/python.exe venv/phase6-task5/mailpit_check.py` exited 0. The real native binary accepted two synthetic single/batch messages over trusted STARTTLS and denied plaintext submission, invalid auth, an untrusted certificate and a recipient outside `example.com`. |
| Native staging rehearsal | `venv/Scripts/python.exe venv/phase6-task5/staging_database_check.py` used a fresh loopback PostgreSQL 18.4 cluster and authenticated Redis 7.4.11. Offline Alembic checked acceptance of the internal staging URL and rejection of a different host. The live loopback migration reached `0015`, and grants allowed the restricted runtime role to read the revision. The seed loaded two admins and ten donors, then refused a repeat. The staging ASGI lifespan and API health passed. Unexpected Host and a login missing reCAPTCHA were rejected. The first run passed functional checks but Redis shutdown interrupted fixture cleanup. Stopped the named PostgreSQL fixture with `pg_ctl -D D:/LifeConnect/venv/phase6-task5/postgres-n8nay0ak/pg -m fast -w stop`. The corrected launcher separated cleanup, avoided Redis retries during shutdown, and the rerun passed and exited 0 with both fixture services stopped. |
| Static checks | `venv/Scripts/python.exe -m ruff check --no-cache --select E9,F63,F7,F82 app/config.py app/services/email_service.py migrations/env.py scripts/load_dev_data.py tests/test_deploy_config.py tests/test_backend_reliability.py tests/test_load_dev_data.py` and `git diff --check` passed. Existing line-ending notices remain. |

### Remaining verification and approvals

`docker version` and `docker --host npipe:////./pipe/dockerDesktopLinuxEngine version` found no Docker engine pipe. Windows supplied PostgreSQL 18 rather than 16. Native checks covered the staged app profile on Windows and a separate loopback Mailpit process. Linux Compose startup, PostgreSQL 16, volume permissions, actual Docker network isolation and staging TLS in that model remain unverified. The staging guide contains the exact setup sequence for an approved Linux host. Full browser workflows require separately approved staging credentials and matching reCAPTCHA keys. [Staging deployment guide](docs/STAGING.md) · [Cumulative backlog](FINAL_REMEDIATION_BACKLOG.md)

The branch remained `development`, synchronized with `origin/development` at `92e979d838d24dc9fb2208906821c3b14c8b7087`, with zero divergence, no staged changes and no conflicts. Changes are local and uncommitted. No branch, commit, push, remote CI run or staging deployment was created. **Task 6 awaits explicit approval. Production release decision remains NO-GO.**

## Task 6. Production-equivalent end-to-end verification

**Status: PARTIAL.** Local critical workflow verification is complete, with Windows-specific skips and one full-suite fixture failure corrected and retested in isolation. Integrated Linux and PostgreSQL 16 staging verification remains blocked.

### Baseline and scope

Phase 5 reported 751 backend tests passed, two skips and 121 warnings. It also reported 61 frontend tests, 78 API contract and authorization tests, and 43 distinct browser tests passed. Task 5 added staging configuration, verified Compose interpolation and rehearsed startup against local PostgreSQL 18.4 and Redis. The release target remains Linux, Python 3.11 and PostgreSQL 16.

The Task 6 plan was to rerun backend, frontend, browser and API regressions, use disposable PostgreSQL and Redis for native integrations, and exercise the staging profile locally with synthetic data. The benchmark uses one native API worker and synthetic workloads. The offline Linux guest checks selected production-runtime behaviors under Python 3.11. This workspace has no Docker Linux engine pipe or PostgreSQL 16 installation. WSL2 previously returned `HCS_E_HYPERV_NOT_INSTALLED`. No hosted staging or live production environment was exercised.

### Findings and changes

- **Medium · request idempotency.** Two concurrent identical submissions again returned 201 and created two rows in disposable PostgreSQL. The UI duplicate-click guard and server idempotency cover different cases. The gap remains open as `LC-006`.
- **Medium · load evidence.** The bounded benchmark reached eight simultaneous dashboard clients on one worker with a four-connection pool. This run supplies local regression evidence. Representative multi-worker capacity, long-duration load and approved performance objectives remain open as `LC-011`.
- **Low · bundle size.** Vite repeated its 500 kB chunk warning. The staging-profile JavaScript entry is 557.28 kB minified and 141.65 kB gzip. `LC-022` remains open.
- **Low · test isolation.** The staging Redis regression read the developer dotenv. Its `DEBUG` setting caused staging validation to stop before the expected Redis assertion. The test now uses explicit synthetic staging settings and disables dotenv loading. The assertion still requires staging to reject memory-backed rate limiting.
- **High · security incident.** The previously escalated historical sensitive-data and password-hash incident remains an open release gate, `LC-001`.

Task 6 updates `tests/test_rate_limit_config.py`, this progress report and `FINAL_REMEDIATION_BACKLOG.md`. Test launchers, fixture data, logs and frontend builds are in ignored `venv/` paths.

### Verification and command record

| Check | Command and observed result |
| --- | --- |
| Frontend tests and lint | `npm.cmd test` and `npm.cmd run lint` in `frontend/` passed. The test runner reported **61 passed, zero failures or skips**. |
| Browser and staging-profile builds | Ran the Vite `build()` API with `envFile: false`, `VITE_API_URL=''`, and `build.outDir` set to `../venv/phase6-task6/browser-dist` and `../venv/phase6-task6/staging-dist` respectively. The browser fixture had an empty `VITE_RECAPTCHA_SITE_KEY`. The staging-profile bundle used a synthetic public key. Both builds passed with the large entry warning. |
| Bundle inspection | `venv/Scripts/python.exe venv/phase6-task6/audit_bundle.py` passed for both builds. Both contained same-origin API paths. The only loopback literals were two React Router URL-parser bases. The audit found zero other loopback URL literals, private-key markers, PostgreSQL or Redis DSNs, source maps and the checked React development diagnostic. The synthetic public site key appeared only in the staging-profile build. The initial broad literal scan flagged the two parser bases, which were traced to the installed dependency before narrowing the check. |
| Browser and Nginx HTTPS | With `PYTHONPATH` including `venv` and `LC_PHASE5_FRONTEND_BUILD` pointing to the new browser bundle, `venv/Scripts/python.exe venv/phase5_task3_https.py` reported **1 passed, 16 warnings in 35.99 s**. The native Nginx and Edge fixture used locally trusted temporary TLS, exercised same-origin API routing and a React deep link, and verified secure-cookie refresh/logout, admin editing and protected certificate download. |
| Chromium workflow regression | Ran the 14 `tests/browser*.py` modules outside the dedicated HTTPS fixture against the freshly built browser bundle. **42 passed, zero skips, 16 warnings in 799.03 s.** The separate HTTPS case brings the total to **43 distinct passes**. The workflow selection included verified enrollment, OTP-based password reset, donor profile and availability, blood-request submission, approval, decline, closure of expired requests, admin management, account erasure and responsive routing. |
| API contract and authorization | `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_api_contract.py tests/test_authorization_matrix.py tests/test_session_origin.py tests/test_refresh_sessions.py tests/test_session_revocation.py --tb=short --show-capture=no` reported **78 passed, zero skips, 16 warnings in 89.27 s**. The contract snapshot, role and bearer requirements, trusted origin, session rotation and revocation assertions passed. These tests also belong to the full backend suite. |
| Deployment configuration regression | `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_config_validation.py tests/test_deploy_config.py --tb=short --show-capture=no` reported **80 passed, zero skips, 16 warnings in 14.13 s** with the same proxy isolation as the clean backend rerun. |
| Post-fix deployment and rate-limit regression | `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_rate_limit_config.py tests/test_config_validation.py tests/test_deploy_config.py --tb=short --show-capture=no` reported **92 passed, zero skips, 16 warnings in 6.47 s**. This included the staging Redis fixture that failed before the isolation fix. |
| Native staging profile | `venv/Scripts/python.exe venv/phase6-task6/staging_auth.py` exited 0. The staging profile started against newly migrated PostgreSQL **18.4** at `0015` and authenticated Redis. The restricted database role, seed guard and health check passed. The app rejected an unexpected Host, a missing CAPTCHA token and a mock provider response with an unexpected hostname. It accepted the synthetic donor login after the mock returned the staged hostname and checked the real `__Host-` refresh cookie, `Secure`, `HttpOnly`, `SameSite=Strict`, rotation and successful logout. The initial probe expected `SameSite=Lax`; the documented and observed application policy is `Strict`. Correcting the probe and rerunning with fresh services passed. The provider response was mocked at the HTTP boundary. |
| Staging Compose model | `docker compose --project-name lifeconnect-staging --env-file venv/phase6-task5/operator.env -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.staging.yml config --quiet` exited 0, with warnings that the sandbox could not read the user Docker client configuration. `docker --host npipe:////./pipe/dockerDesktopLinuxEngine version` failed because the Docker Linux engine pipe was missing. |
| Bounded concurrency and recovery | `venv/Scripts/python.exe venv/phase5_task9_perf.py final` exited 0. One Windows Uvicorn worker with the development profile, PostgreSQL 18.4, Redis 7.4.11 and a four-connection pool handled **426 measured requests** with all expected response codes. Dashboard p95 was **42/211/423 ms** at 1/4/8 clients. There were eight successful parallel donor logins, 48 refreshes, and eight certificate generations that produced eight files. The expiry job expired 15 synthetic requests. A Redis outage returned **503** with `Retry-After: 1`, then recovered to **200** after restart. The benchmark reused its Phase 5 frontend timing bundle. Fresh bundles were exercised separately in browser regressions. No deployment capacity target was assumed. |
| New offline Linux results | `venv/Scripts/python.exe venv/phase6-task2/linux_check.py --q35` booted Alpine/Linux 6.18.60 with Python 3.11.18 and emitted five passing test markers before the 480-second host timeout. The `--q35 --signal-only` retry hit an IO-APIC timer kernel panic. A `--signal-only` retry using the single-CPU guest with `noapic` booted and timed out after 480 seconds. `venv/Scripts/python.exe venv/phase6-task6/linux_certificate_checks.py --q35` hit the same kernel panic. The certificate-only retry without `--q35` booted and timed out after 360 seconds. There is no completed Task 6 Linux test result. The separate Task 2 Linux scheduler SIGTERM pass remains prior evidence. |

The suites used synthetic accounts and disposable storage. Test SMTP was loopback or mocked. Temporary HTTPS evidence covers the local fixture. Public DNS, a publicly trusted certificate and external provider delivery require staging verification. Raw logs and benchmark metrics are under the ignored test directories.

The frontend build command ran from `frontend/` with the operator dotenv disabled.

```powershell
$env:VITE_API_URL = ''
$env:VITE_RECAPTCHA_SITE_KEY = ''
@'
import { build } from 'vite';
await build({envFile:false, build:{outDir:'../venv/phase6-task6/browser-dist',emptyOutDir:true}});
process.env.VITE_RECAPTCHA_SITE_KEY = 'synthetic-phase6-public-site-key';
await build({envFile:false, build:{outDir:'../venv/phase6-task6/staging-dist',emptyOutDir:true}});
'@ | node --input-type=module
```

The browser commands ran from the repository root with synthetic settings. The launchers selected headless Microsoft Edge, local fixtures and the fresh browser bundle.

```powershell
$env:PYTHONPATH = "$PWD/venv"
$env:LC_PHASE5_FRONTEND_BUILD = "$PWD/venv/phase6-task6/browser-dist"
$env:GOOGLE_MAPS_BASE_URL = 'http://127.0.0.1:1/'
$env:PYTHONDONTWRITEBYTECODE = '1'
$browser = @(rg --files tests -g 'browser*.py' | Where-Object { $_ -notmatch 'browser_https_session' })
venv/Scripts/python.exe venv/integration_browser_20261128.py -p phase5_task2_assets @browser --tb=short --show-capture=no
venv/Scripts/python.exe venv/phase5_task3_https.py
```

The first backend invocation set `GOOGLE_MAPS_BASE_URL` to a closed loopback address. It reported **19 failed, 775 passed, 3 skipped, 119 warnings in 1599.36 s**. All failures were configuration cases in `test_config_validation.py`, `test_deploy_config.py` and `test_rate_limit_config.py`. The test-launcher override reached tests that instantiate the staging and production profiles. Those profiles correctly require the approved Maps endpoint. The second run removed the override and directed external proxy-aware HTTP clients to a closed loopback proxy. The test launchers use separate loopback databases and synthetic provider credentials. Both backend runs used normal pytest collection with `-q -ra -p no:cacheprovider --basetemp <disposable-workspace>/pytest-tmp`.

```powershell
Remove-Item Env:GOOGLE_MAPS_BASE_URL -ErrorAction SilentlyContinue
$env:HTTPS_PROXY = 'http://127.0.0.1:1'
$env:HTTP_PROXY = 'http://127.0.0.1:1'
$env:ALL_PROXY = 'http://127.0.0.1:1'
$env:NO_PROXY = 'localhost,127.0.0.1,::1'
$env:PYTHONDONTWRITEBYTECODE = '1'
venv/Scripts/python.exe venv/integration_verify_20261128.py
```

The second full backend run reported **793 passed, 1 failed, 3 skipped, 119 warnings in 1440.98 s**. The sole failure was `tests/test_rate_limit_config.py::test_staging_requires_shared_redis`. A focused reproduction confirmed `DEBUG` from the developer dotenv reached deployment validation first. The fixture fix passed the 92-test regression above. The full suite ran before that test-only correction. The post-fix full run remains part of the final Phase 6 regression. The logs for both full runs are `venv/integration-final-3xkx8xfu/pytest.log` and `venv/integration-final-9wwpegna/pytest.log`. The Windows skips were the forbidden filename characters and unavailable symlink privilege cases in `test_certificate_hardening.py`, plus POSIX SIGTERM handling in `test_scheduler.py`. The focused syntax pass used `venv/Scripts/python.exe -m ruff check --no-cache --select E9,F63,F7,F82 tests/test_rate_limit_config.py`.

The local backend, browser and load suites covered donor and administrator authentication, enrollment, OTP and recovery, refresh and expiry, role-based access and account erasure. They also covered donor profile, availability and eligibility, the request lifecycle, administrator operations and the certificate lifecycle, including synthetic SMTP handoff. Clean and historical migrations, paired recovery, PostgreSQL transactions, Redis outage/restart and scheduler expiry had disposable local fixtures. Production certificate storage, deployed scheduler process behavior and provider delivery still need the integrated staging run.

### Environment results and approvals

| Environment | Result |
| --- | --- |
| Local Windows | Python 3.14.5 with disposable PostgreSQL 18.4, Redis 7.4.11, Microsoft Edge, native Nginx and temporary local TLS. The native staging-profile rehearsal used ASGI transport and a mocked reCAPTCHA response. |
| Production-equivalent | **BLOCKED** for the combined Linux/Python 3.11/PostgreSQL 16 stack, including built images, volume ownership and persistence, and container-network isolation. The offline Python 3.11 guest attempts and the separate Windows checks provide partial evidence. |
| Hosted staging | **NOT TESTED.** Requires an authorized Linux host and separate staging DNS, TLS and provider inputs. Repeat the workflow and multi-worker load tests on that stack, including the approved provider sandbox checks. [Staging procedure](docs/STAGING.md) |
| Live production | **NOT TESTED.** Production authorization depends on the final cumulative remediation stage and closure of the historical sensitive-data incident. |

`git diff --check` passed with existing line-ending notices. Local `development` and `origin/development` point to `92e979d838d24dc9fb2208906821c3b14c8b7087` with zero divergence and no staged changes or unresolved conflicts. No branches, commits, pushes, remote CI runs or deployments were created. **Production release decision remains NO-GO. Task 7 requires explicit approval.**

## Task 7. Logging, monitoring and alerting

**Status: PARTIAL.** The monitoring changes and local checks are complete. Hosted alert delivery, Docker retention and Linux staging rehearsals remain unverified.

### Baseline, findings and changes

Task 7 began after explicit approval on `development`. The API readiness endpoint already exercised shared rate limiting and PostgreSQL. Nginx had a private liveness endpoint, Redis an authenticated probe, and PostgreSQL a TCP readiness check. Logs already omitted most submitted values, but ordinary API and edge events had no common reference. Standard Python logs were plain text even in deployed profiles. The proxy access log omitted paths, but rejected-request query markers could reach the Nginx HTTP error log. Production Compose did not set per-container log retention. Scheduler logs did not offer one stable event for completed, failed, missed or skipped work.

- **Medium · retained request diagnostics.** Production and staging use a structured edge access log that retains status, timing, traffic class and the API's validated correlation ID. Nginx discards raw HTTP-context error diagnostics and preserves main-process diagnostics. Deployed PostgreSQL retains terse fatal/panic diagnostics and suppresses routine failing SQL text. Provider errors, certificate font failures and application traces avoid raw diagnostic payloads. Migration and engine diagnostics remain operator-restricted.
- **Medium · request and background job visibility.** Every API HTTP response has a server-generated `X-Request-ID`. Python JSON events link that ID to fixed request metadata and the existing application `error_id` without copying inbound IDs, URLs, headers or bodies. Scheduler outcome events distinguish success, error, missed execution, overlap and advisory-lock skips. Success follows the database transaction. Email relay acceptance, delivery failure and erasure-file retries remain distinct operational signals.
- **Medium · retention and alert ownership.** Production services use the Docker `local` driver with `10m` per log file and three files per container. The operations guide covers API availability and latency, 5xx and 429 rates, database connections and storage, Redis memory and persistence, jobs, certificates, mail, escalation and synthetic incident rehearsal. All alert thresholds, recipients, acknowledgement targets and the suggested sanitized retention are provisional.

Task 7 changed `app/core/logging.py`, `app/core/middleware.py`, `app/core/scheduler.py`, `app/main.py`, `app/services/certificate_service.py`, `app/tasks/scheduled_jobs.py`, `frontend/nginx-upstream.conf`, `docker-compose.prod.yml`, `tests/browser_https_session.py`, `tests/test_log_hygiene.py`, `tests/test_scheduler.py`, `tests/test_deploy_config.py`, `docs/setup.md`, `docs/STAGING.md`, this report and `FINAL_REMEDIATION_BACKLOG.md`. It added `docs/OPERATIONS.md`. Disposable fixture artifacts are ignored under `venv/`.

### Verification and command record

| Check | Command and observed result |
| --- | --- |
| Native Uvicorn logging | `venv/Scripts/python.exe venv/phase6-task7/api_json.py` passed. The real Uvicorn entry point with the deployed-format `test` profile, in-memory SQLite and synthetic config produced JSON for 200 readiness, 422 validation and 404 unmatched requests. Response IDs matched the log events, and the synthetic header, query and path marker did not appear. |
| Native Nginx TLS and edge signals | `venv/Scripts/python.exe venv/phase6-task7/nginx_checks.py final` passed. The rendered template passed `nginx -t`, local temporary-TLS routing, redirect and certificate reload. The 413 and proxy 200 events remained usable and the rejected query marker was absent from retained logs. On Windows the fixture maps `/dev/null` to `NUL` and omits the shared zones only after syntax validation for the reload exercise. |
| Browser HTTPS regression | `venv/Scripts/python.exe venv/phase5_task3_https.py` with `LC_PHASE5_FRONTEND_BUILD` pointing to the verified Task 6 browser bundle reported **1 passed, 16 warnings in 11.80 s** on the final run. The edge event matched the API response ID, and an oversized request returned 413 without its query marker reaching the retained logs. |
| Focused local Python regression | `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_log_hygiene.py tests/test_diagnostics.py tests/test_health.py tests/test_error_responses.py tests/test_scheduler.py tests/test_deploy_config.py tests/test_mail_delivery.py tests/test_certificate_hardening.py tests/test_api_contract.py --tb=short --show-capture=no` reported **90 passed, 4 skipped, 16 warnings in 23.70 s**. Skips were POSIX SIGTERM, the advisory-lock test requiring PostgreSQL, and Windows filename and symlink limitations. |
| Disposable PostgreSQL and Redis regression | `venv/Scripts/python.exe venv/phase6-task7/service_checks.py` reported **117 passed, 3 skipped, 16 warnings in 74.19 s**. It verified PostgreSQL 18.4's `fatal/panic/terse` settings, absence of a synthetic failing SQL marker from its retained server log, PostgreSQL and Redis counters, Redis fail-closed outage/restart recovery, readiness error safety, scheduler outcomes and the PostgreSQL advisory lock, and local/mock mail handoff. The skips were POSIX SIGTERM, Windows filename characters and missing Windows symlink privilege. Final log `venv/phase6-task7-services-126oni86/pytest.log`. |
| Compose model | `docker compose --env-file venv/phase6-task5/operator.env -f docker-compose.yml -f docker-compose.prod.yml --profile migration config --quiet` passed. The staging counterpart with `--project-name lifeconnect-staging` and `-f docker-compose.staging.yml` passed too. The Docker client warned that it could not read the user configuration in the sandbox. |
| Guide and static checks | `bash -n` parsed all four shell examples from `docs/OPERATIONS.md`. A local Python parser read the native edge log and calculated a sample p95 of 0.009 seconds across five synthetic API requests. `jq` was unavailable, so its examples were checked as shell syntax and the aggregation was exercised with Python. Focused `ruff check --no-cache --select E9,F63,F7,F82` on the ten changed Python files and `git diff --check` passed. |

The initial focused run reported **88 passed, one failed and four skipped**. Its new test incorrectly expected a health request with an unknown query parameter to return 200. Application validation correctly returned 422. An interim run against disposable services then exposed an expectation for the composed URL prefix. FastAPI provides the route's local declared path. The final request event records that path and the stable operation. Tests independently check successful, rejected and unmatched requests and preserve existing API validation. The initial disposable run reported **116 passed, one failed, three skipped and 16 warnings in 85.24 s** before the route expectation was corrected.

### Remaining verification and approval

`docker --host npipe:////./pipe/dockerDesktopLinuxEngine version` failed because its engine pipe was absent. The local fixtures used Windows, temporary TLS, PostgreSQL 18.4 and synthetic accounts. Native log-format tests and Compose model checks do not establish retention on built Alpine images, PostgreSQL 16 runtime behavior, host metrics, public TLS availability, or alert delivery. Rehearse these on the authorized Linux staging host with disposable failure scenarios and record alert acknowledgements and recovery. Operations and privacy owners must approve retention, escalation, the alert channel and thresholds. The previously escalated historical sensitive-data incident remains an open release gate. [Monitoring and operations guide](docs/OPERATIONS.md) · [Cumulative remediation backlog](FINAL_REMEDIATION_BACKLOG.md)

`development` and `origin/development` remained synchronized at `92e979d838d24dc9fb2208906821c3b14c8b7087` with zero divergence, no staged files and no unresolved conflicts. Task 7 changes are local and uncommitted. No branch, commit, push, remote CI run, alert delivery or deployment was created. **Production remains NO-GO. Task 8 requires explicit approval.**

## Task 8. Production backups, disaster recovery and rollback

**Status: PARTIAL.** Local encrypted backup, isolated restore and rollback configuration verification are complete. Linux scheduling, off-site recovery and production-scale objectives remain unverified.

### Baseline, findings and changes

Task 8 began after explicit approval on `development`. The existing format-1 bundle paired a PostgreSQL custom dump with certificate bytes, names and timestamps. It refused a reused output, verified hashes before creating a fresh isolated database, restored atomically and checked the Alembic revision and database locale defaults. Capture relied on manual writer barriers, protected plaintext scratch and separately approved encrypted storage. There was no reproducible encryption workflow, timer entry point, or isolated bulk session invalidation procedure. The baseline test run reported **3 passed, 16 warnings in 86.78 s**. It recorded a 49,011-byte synthetic bundle, 1.499 s capture, 2.035 s restore and 7.963 s verification after fixture setup.

- **High · recovery-point confidentiality and authenticity.** The archive tool seals the verified pair to a full GnuPG recipient fingerprint and publishes without replacing a previous artifact. Recovery compares the archive with an independently authenticated SHA-256 before extraction, verifies decryption and the existing manifest and preserves certificate nanosecond timestamps. Private-key custody is separate from capture. Plaintext scratch requires encrypted storage and operator-controlled retention.
- **High · consistent capture and safe resumption.** The scheduled wrapper requires a public-only keyring and site-specific executable quiesce/resume hooks. It serializes scheduled runs, captures only after the quiesce hook succeeds, restores prior writer state before encryption, and attempts the resume hook on failure. The documented systemd schedule is provisional. The production hook implementations, approval, off-site transfer and catalog flow must be supplied and verified on authorized staging.
- **High · restored security and privacy state.** The guarded SQL invalidates access and refresh sessions and clears outstanding OTPs on a newly named isolated recovery database only. The disaster recovery guide requires independent cluster verification and a separately authorized signing-key change. The recovered application verifies an approved erasure whose pending receipt existed in the dump. An approval for a request opened later can lack a receipt, so the privacy owner and DBA must verify replay separately before cutover. `LC-032` records that gap.
- **High · failed-deployment compatibility.** The runbook distinguishes rollback with schema-compatible prior images, failed migrations, and cutover after later writes. Preserve and switch database and certificate state together. Reconcile approved erasures and later writes before restoring traffic. A schema downgrade requires clone evidence, data-loss acceptance and separate approval.

Task 8 added `scripts/recovery_archive.py`, `scripts/scheduled_recovery_backup.sh` and `scripts/revoke_restored_sessions.sql`. It modified `scripts/recovery_bundle.py`, `tests/test_recovery_bundle.py`, `docs/DISASTER_RECOVERY.md`, `docs/setup.md`, this report and `FINAL_REMEDIATION_BACKLOG.md`. Disposable fixtures and local diagnostics under `venv/` remain ignored.

### Verification and command record

- `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_recovery_bundle.py -s --tb=short --show-capture=no` was the baseline and integrated drill command. It invoked two new password-protected loopback PostgreSQL 18.4 clusters for the integration case. The final runs added Git's GnuPG 2.4.9 to PATH alongside the matching PostgreSQL binaries. All records, files, passwords and key material were synthetic.
- The first focused encryption run reported **two passes, one setup error and one deselection**. Git's MSYS GnuPG interpreted a Windows drive path passed as `--homedir` as relative. Using the explicit keyring as the subprocess working directory and `--homedir .` made the invocation portable. The corrected focused invocation added `-k 'not test_paired_backup_and_restore'` and yielded **3 passed, 1 deselected, 16 warnings in 4.25 s**. It rejected the public-only ring at decryption, rejected a mismatched catalog digest before extraction, withheld the manifest on a truncated OpenPGP stream even with that stream's digest, preserved subsecond timestamps, and refused to replace an existing encrypted archive.
- The first integrated encrypted drill reported **4 passed, 16 warnings in 79.93 s**. It captured a 49,006-byte plaintext bundle in 1.043 s, sealed and opened it in 0.986 s, restored in 2.424 s, and verified the result in 6.975 s after cluster provisioning. It recovered the one request in the point while the source advanced to two. The complete drill ran the guarded credential script only against synthetic databases and verified an unauthorized source-target invocation failed.
- `venv/Scripts/python.exe venv/phase6-task8/schedule_probe.py` passed seven Git Bash wrapper simulations using mocked host commands. It checked capture before seal, resume before seal, a held lock and a keyring with a secret key, quiesce failure, capture failure, resume failure and seal failure. These simulations exercise shell control flow. They do not exercise production Docker hooks or an actual systemd timer.
- The final integrated invocation reported **4 passed, zero skips, 16 warnings in 83.03 s**. It captured a 49,018-byte plaintext bundle in **1.142 s**, sealed and opened it in **1.373 s**, restored in **2.469 s**, and verified in **8.584 s** after cluster setup. It checked exact timestamps, Alembic head and schema consistency, restored foreign keys and ownership records, admin-only access to a modern certificate, pending erasure reconciliation, restored donor and admin credential invalidation, OTP removal and fresh donor login. Two requests existed on the advanced source and one on the recovered point. The test also verified that a failed dump restore left an isolated empty database and that retry used a different destination. These measurements use small synthetic data and exclude infrastructure preparation, off-site retrieval, custody, approval and cutover.
- `venv/Scripts/python.exe venv/phase6-task8/runbook_check.py` parsed six guide snippets with Git Bash `-n` and two systemd examples as INI. An initial checker expected five shell blocks. It was corrected to cover all six. `docker compose --env-file venv/phase6-task5/operator.env -f docker-compose.yml -f docker-compose.prod.yml -f venv/phase6-task8/rollback-model.yml config --images` resolved the documented rollback overlay with three synthetic pinned image references. No services or image pulls ran. The wrapper also passed `bash -n scripts/scheduled_recovery_backup.sh`. `venv/Scripts/python.exe -m ruff check --no-cache --select E9,F63,F7,F82 scripts/recovery_archive.py scripts/recovery_bundle.py tests/test_recovery_bundle.py` and `git diff --check` passed.

### Remaining verification and approvals

`docker --host npipe:////./pipe/dockerDesktopLinuxEngine version` could not find the Linux engine pipe. Native PostgreSQL 18.4 and GnuPG 2.4.9 verify the local procedure. A Linux staging drill still needs PostgreSQL 16, protected capture and archive filesystems, actual certificate mount permissions, maintenance hooks, systemd enablement, the independent catalog and approved off-site storage and key escrow. Staging must verify restoration and rollback images against a representative dataset, including a separate absent-receipt erasure reconciliation. Production-scale recovery targets were not measured. The 24-hour RPO, four-hour RTO, 30-day retention, window and operational owners remain provisional until approved. Signing-key rotation, live credential revocation and a cutover require separate authorization. [Disaster recovery and rollback runbook](docs/DISASTER_RECOVERY.md) · [Cumulative remediation backlog](FINAL_REMEDIATION_BACKLOG.md)

`development` and `origin/development` remained synchronized at `92e979d838d24dc9fb2208906821c3b14c8b7087` with zero divergence, no staged files and no conflicts. No branches, commits, pushes, remote CI, off-site uploads, live restorations, production credential changes or deployments were created. **Production remains NO-GO. Task 9 requires explicit approval.**

## Task 9. Final defensive security and privacy verification

**Status: PARTIAL.** The local defensive checks and packaging fix passed. Historical incident closure, deployed infrastructure evidence and privacy approvals remain open release gates.

### Baseline and findings

Task 9 began after explicit approval on `development`. Prior local evidence covered bearer and cookie sessions, exact Origins and trusted hosts, Redis failure handling, private certificate access, temporary TLS, and encrypted backup restoration. Linux container runtime, public TLS and provider tests were still unavailable. The scope was a source review and existing local defensive regressions using disposable services and synthetic accounts. No live probes, real data access, credential changes or history changes were authorized.

- **High · confirmed historical incident and mandatory release blocker.** Personal information, identity numbers and password hashes in earlier Git content remain an open incident. Task 9 re-escalated the known release impact. The current redacted scanner reports do not provide closure for that incident. Owners must scope reachable and external copies, authorize containment, preserve evidence, and decide credential and notification actions. [Incident procedure](docs/HISTORY_SCRUB.md) · `LC-001`
- **Medium · recovery release packaging.** `.gitignore` hid the guarded recovery-only session revocation SQL under its broad dump rule. A narrow exception makes that operator script visible. The broad SQL and dump exclusions remain. Both Docker contexts and Git now exclude the named encrypted recovery artifact format and its partial files. The static context regressions and Git ignore checks passed. The operator script remains outside application image build context.
- **High · unresolved product and operations findings.** Prior tests established uncertain logout revocation (`LC-007`) and in-process mail loss on crash (`LC-008`). Confirmed duplicate request rows (`LC-006`) and duplicate certificates (`LC-013`) remain open. Task 9 did not treat successful normal logout, relay handoff or the single-form guard as resolution of these scenarios. The cumulative remediation stage must close or obtain the applicable release decision for each unresolved finding.
- **Medium/high · incomplete deployed evidence.** Legacy donor data and historical certificate ownership require privacy-owner review. Staging must still verify actual storage authorization, Linux startup grants and secret mounts, final image security, provider behavior, backup custody and replay of approved erasures whose receipts are absent from the recovery point. [Cumulative remediation backlog](FINAL_REMEDIATION_BACKLOG.md)

Task 9 modified `.gitignore`, `.dockerignore`, `frontend/.dockerignore`, `tests/test_docker_context.py`, `docs/HISTORY_SCRUB.md`, this report and `FINAL_REMEDIATION_BACKLOG.md`. Ignored local audit reports and the source snapshot are under `venv/phase6-task9/`.

### Defensive checks and observed results

| Review area | Current evidence | Remaining release requirement |
| --- | --- | --- |
| Authorization, authentication, OTP, password recovery and sessions | Source review confirmed HS256-only JWT decoding, expiry, current account and token-version checks, refresh rotation and revocation, per-account OTP windows, and production cookie flags. Direct API authorization, refresh race, abuse controls and erasure regressions used synthetic accounts. | Confirm real staging provider settings. Keep the unconfirmed-logout case open. |
| Origin validation, CSRF, CORS and trusted proxy | API session-origin validation and CORS are separate checks. The HTTPS fixture verified loopback redirect, fixed forwarded headers, rejected unexpected Hosts and SNI, and public routes excluding private probes and certificate paths. | Public CA, firewall, published ports, Linux runtime and DNS need staging evidence. |
| PostgreSQL and Redis | Reviewed distinct migration and runtime roles, restricted runtime startup, private networks, shared Redis throttling and fail-closed outage behavior. Disposable PostgreSQL and Redis cases exercised refresh races, shared quotas, restart and recovery. | Repeat on PostgreSQL 16 and the Linux Compose stack with approved secrets and networking. |
| Certificates, logs and privacy | Existing local regressions verified authenticated access and owner records, sensitive exception logging, retention/erasure controls and blocked raw static storage. Native Nginx preserved the safe 413 record without the synthetic query marker. | Verify deployed volume UID, quotas, permissions and log collector behavior. Privacy notice, retention periods and a verified contact channel await approval. |
| Backups and incident response | Task 8 local encrypted restore and revoked-session tests remain the baseline. Task 9 verified the guarded operator script is visible in the release inventory while exports and encrypted bundles are excluded. | Confirm off-site custody and recovery, the absent-receipt replay process, and verified closure of the historical incident. |
| Dependency and image posture | Current lock-based Python advisory queries and the npm audit returned zero known advisories. Both builds' context exclusions passed static regressions. | Direct clean resolution, approved base digests, final built-image scans and hosted gates remain open. |

- The disposable service selection ran as `venv/Scripts/python.exe venv/phase5_task1_verify.py phase6-task9-security` with the following files and `--tb=short --show-capture=no`. It reported **215 passed, 2 skipped, 89 warnings in 156.82 s**. The skips were Windows filename-character and symlink privilege limits. The result is a targeted selection and its coverage is separate from the final full-suite measurement. Log `venv/phase5-task1-37jglhkx/pytest.log`.

  ```text
  tests/test_authorization_matrix.py tests/test_session_origin.py tests/test_session_revocation.py
  tests/test_refresh_sessions.py tests/test_refresh_race.py tests/test_otp_window.py
  tests/test_account_rate_limits.py tests/test_rate_limit_config.py tests/test_redis_reliability.py
  tests/test_security_regressions.py tests/test_certificate_lifecycle.py tests/test_certificate_hardening.py
  tests/test_erasure.py tests/test_log_hygiene.py tests/test_deploy_config.py tests/test_supply_chain.py
  ```

- `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_docker_context.py tests/test_deploy_config.py tests/test_api_contract.py --tb=short --show-capture=no` reported **95 passed, zero skips, 16 warnings in 15.63 s** after the ignore-file updates. `git check-ignore --no-index --quiet` matched synthetic ordinary SQL exports, encrypted archives and partials. The same check returned the expected nonignored status for `scripts/revoke_restored_sessions.sql` and `git ls-files --others --exclude-standard -- scripts/revoke_restored_sessions.sql` listed it.
- `npm.cmd test` in `frontend/` reported **61 passed, zero failures or skips**, including the warning when server logout cannot be confirmed. `venv/Scripts/python.exe venv/phase6-task7/nginx_checks.py final` passed native syntax, temporary TLS, Host/SNI, private-route, forwarding, log privacy and certificate reload checks. `docker compose --env-file venv/phase6-task5/operator.env -f docker-compose.yml -f docker-compose.prod.yml --profile migration config --quiet` passed the model check.
- `npm.cmd audit --registry=https://registry.npmjs.org --cache ../venv/phase6-task9/npm-cache --json` in `frontend/` returned **248 audited dependencies and zero known advisories**. The initial sandbox attempt could not access the advisory endpoint. The approved retry used a workspace cache and succeeded.
- For each of `py311` and `py312plus`, `venv/Scripts/python.exe -m pip_audit --disable-pip --no-deps --progress-spinner off --cache-dir venv/phase6-task9/cache-<target> -r requirements.txt -r requirements-redis.txt -r requirements-dev.txt -r requirements-browser.txt -r venv/phase5-task5-<target>-pins.txt --format json -o venv/phase6-task9/<target>-audit.json` queried PyPI and returned **57 package records, zero skips, zero known advisories**. Default attempts failed with socket permission error 10013. Approved registry retries succeeded. `venv/Scripts/python.exe -m pip check` found no broken installed requirements. The lock-based audit uses the existing resolved marker pin sets and does not resolve packages afresh.
- `venv/Scripts/python.exe -m ruff check --no-cache --select S --output-format json --output-file venv/phase6-task9/ruff-security.json app scripts` exited 1 with **12 candidates**. The seven token/schema/rate-limit literals are protocol strings or policy values. One SQL construction builds a lock from a fixed fixture table allowlist. Four subprocess findings use fixed tools with argument lists and shell execution disabled, including the new GnuPG wrapper. Source triage found no new confirmed vulnerability in these matches.
- `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_config_validation.py tests/test_recaptcha_enforcement.py tests/test_diagnostics.py --tb=short --show-capture=no` reported **66 passed, zero skips, 16 warnings in 9.76 s**. `venv/Scripts/python.exe venv/phase6-task6/staging_auth.py` exited 0 against fresh PostgreSQL 18.4 and authenticated Redis. The synthetic rehearsal used the staging profile and restricted role, exercised migration `0015`, rejected unexpected Host and missing or wrong-host CAPTCHA, and verified donor login, cookie attributes, refresh and logout with the provider response mocked.
- `venv/Scripts/python.exe venv/phase6-task9/secrets_check.py` ran Gitleaks 8.30.1 over a release-source snapshot and local reachable Git history. The final repeat used a separate output directory under `venv/phase6-task9/final/`. Both repeats returned **zero redacted findings** for source and history. History scanned 146 commits with `git . --log-opts='--all --full-history --no-textconv'`. Both commands used `--redact=100 --no-banner --ignore-gitleaks-allow`, an empty exception path, and JSON reports. The source snapshot included the current worktree and all Phase 6 deliverables, excluding ignored fixture artifacts, operator env files and unrelated local settings. This evidence is limited to Gitleaks' rules and locally reachable refs. It does not close the historical personal-data and password-hash incident.

### Release impact and approvals

| Mandatory gate | Task 9 status |
| --- | --- |
| Historical personal-data and password-hash incident (`LC-001`) | **FAIL.** The incident remains open. Owners must authorize containment and confirm closure. |
| Final Linux runtime and built-image security (`LC-002`, `LC-003`, `LC-029`) | **BLOCKED.** `docker --host npipe:////./pipe/dockerDesktopLinuxEngine version` could not find its pipe. No final images were built or scanned. PostgreSQL 16, image digests and mounted secret/storage permissions still require verification. |
| Deployment network and external services (`LC-005`, `LC-010`, `LC-012`, `LC-028`) | **PARTIAL.** Static and loopback evidence passed. Public DNS and TLS, firewall, actual Docker isolation, operations alerting and approved external providers still need staging evidence. |
| Privacy notice, retention and incident authority (`LC-014`) | **OWNER APPROVAL REQUIRED.** Publish the verified contact and approved retention and processing terms before release. |
| Backup custody, recovery, legacy ownership and replay (`LC-009`, `LC-019`, `LC-021`, `LC-032`) | **PARTIAL.** Local synthetic checks passed. Deployed storage, legacy records, off-site recovery and absent-receipt replay remain open. |
| Hosted CI and package resolution (`LC-004`) | **PARTIAL.** Local source and lock audits passed. Hosted enforcement and fresh clean dependency resolution still need evidence. |

No new critical security finding was confirmed within the scoped review. The historical incident, infrastructure gates and required cumulative remediation keep the release at **NO-GO**. Production and staging remained untouched. The checked-out branch remained `development`, synchronized with `origin/development` at `92e979d838d24dc9fb2208906821c3b14c8b7087`, zero divergence, no conflicts and no staged files. `git diff --check` passed with existing line-ending notices. No branch, commit, push, remote CI run, live probe, credential action or deployment was created. **Task 10 requires explicit approval.**

## Task 10. Final production deployment readiness

**Status: PARTIAL.** The release package, final native regression, and local quality gates are complete. The production-equivalent infrastructure, hosted release gates, privacy approvals, and incident closure remain open.

### Baseline and deployment package

Task 10 began after explicit approval. `development` and `origin/development` remained at `92e979d838d24dc9fb2208906821c3b14c8b7087`, with no divergence, conflicts or staged files. Tasks 1–9 supplied local implementation evidence. The known Docker Linux pipe continued to be absent. No compatible production, hosted staging, providers or live CI were authorized in this task.

- **High · artifact promotion.** The previous production start example used `--build`. Rebuilding after a scan can change resolved packages or the result being promoted. The release overlay removes service build instructions and uses the audited API image for API, scheduler and migration. It requires explicitly selected frontend, PostgreSQL and Redis images. The operator procedure verifies complete registry digests against the approved inventory and runs only preloaded artifacts. Staging's frontend uses its independent public reCAPTCHA site key.
- **Medium · quality regression.** The first local replica of the CI delta gate placed its reference under `venv`, which Black excludes. Repeating the comparison using a temporary source snapshot outside the ignored directory measured **2 new Ruff, 369 new Black and 2 new strict mypy findings** relative to the actual Phase 6 entry tree. Task 10 corrected the affected Phase 6 imports and type annotations and formatted changed regions only. The existing comparator and quality policy were used. No baseline debt was waived.
- The release guide assembles approved host prerequisites, immutable promotion, exact migration and health steps, staged smoke checks, release recording and rollback. `docs/RELEASE_CHECKLIST.md` and `PHASE_6_COMPLETION_REPORT.md` are the new handoff documents. The current environmental gaps, incident closure and final remediation stage still prevent authorization.

### Verification

- Fresh frontend tests and lint passed. Vite built two production-mode bundles with the operator dotenv disabled. The browser build omits the CAPTCHA site key for the synthetic fixture. The staging-profile build uses a synthetic public site key. Bundle checks identified two React Router parser literals for `localhost`, no loopback API URL, no private-key or datastore DSN markers, and no source maps in either build. The staging entry measured 557.28 kB minified and 141.65 kB gzip and retained the 500 kB Vite warning.
- `venv/Scripts/python.exe venv/phase6-task10/compose_models.py` verified the resolved release and staging Compose models with synthetic references. The release model contains six services and zero build directives. Only Nginx publishes ports. The API, scheduler and migration share the same reviewed image, and a missing API reference fails interpolation. No image or service operation ran.
- `venv/phase5-task8-actionlint/actionlint.exe -color=false .github/workflows/ci.yml` and the focused syntax/correctness Ruff gate passed. Hosted CI and branch protection remain unverified. `venv/Scripts/python.exe venv/phase6-task6/staging_auth.py` passed against disposable Windows PostgreSQL 18.4 and Redis with a mocked provider.
- The final Python comparator against the Phase 6 entry commit reported zero new Ruff, Black, or strict mypy findings. Local API and authorization reported 78 passes. The broader post-correction selection reported 127 passes and two skips. Chromium reported 42 passes plus the dedicated Nginx HTTPS pass, which passed again after the corrections. Frontend unit and integration tests reported 61 passes.
- The first backend run reported 803 passes and three Windows-only skips before all formatting corrections were complete. The first post-correction run was interrupted at 98% without a final summary or coverage report. `venv/Scripts/python.exe venv/phase5_task1_verify.py phase6-task10-resumed --tb=short --show-capture=no` restarted against fresh disposable PostgreSQL and Redis. Evidence is under `venv/phase5-task1-_8utxkc5/`.
- After resumption, `venv/Scripts/python.exe venv/phase6-task10/check_package.py` and `venv/Scripts/python.exe venv/phase6-task10/check_guides.py` passed. The package inventory matched 42 modified and 13 added files, the local links and 24 shell snippets passed, and the digest guard accepted an immutable synthetic reference and rejected a mutable tag. The Docker client recheck again found no Linux engine pipe. Only PostgreSQL major version 18 was installed locally.
- The resumed full backend run exited 0 with **804 passed, 3 skipped, 120 warnings in 693.04 s**. Coverage was **90.77% statements, 78.92% branches, and 88.69% combined**. The skips cover Windows filename restrictions and symlink privileges in `tests/test_certificate_hardening.py` and POSIX SIGTERM handling in `tests/test_scheduler.py`. The paired fixture shut down and removed its PostgreSQL PID file and Redis configuration. The tests used disposable PostgreSQL 18 and Redis, with GnuPG available for encrypted restore verification.
- The completion report lists the exact Phase 6 files, full command results, release-gate classifications, and evidence limitations. The operator checklist covers approved image digests, migration, startup, smoke checks and rollback. [Completion report](PHASE_6_COMPLETION_REPORT.md) · [Release checklist](docs/RELEASE_CHECKLIST.md)

### Final disposition

Production remains **NO-GO**. A compatible Linux staging host, PostgreSQL 16, final built-image scans, hosted CI enforcement, public DNS and TLS, real provider checks, off-site recovery and operational approvals remain open. The confirmed historical exposure remains a mandatory blocker. The final cumulative remediation stage requires separate approval. [Remediation backlog](FINAL_REMEDIATION_BACKLOG.md)

Final Git verification confirmed `development` at `92e979d838d24dc9fb2208906821c3b14c8b7087`, zero divergence from the local `origin/development` ref, no staged or unmerged paths, and a passing `git diff --check`. All Phase 6 changes are local and uncommitted. No branch, commit, push, remote CI run, or unauthorized live deployment was created.
