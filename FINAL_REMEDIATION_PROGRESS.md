# Final remediation progress

The committed comparison is development at 68969d2, revision 0015. The working baseline includes the pre-existing uncommitted changes through 0016. Both were measured outside the checkout, without the operator environment file. The previous progress report supplies no pass evidence for this run.

| Baseline measurement | Committed | Working |
| --- | ---: | ---: |
| Frontend unit tests passed / failed / skipped | 61 / 0 / 0 | 62 / 0 / 0 |
| Frontend lint and production build | Passed | Passed |
| Entry JavaScript, minified bytes | 557251 | 558024 |
| Ruff diagnostics, app migrations scripts tests | 667 | 672 |
| Black files requiring formatting, same scope | 157 | 163 |
| mypy errors, app | 201 | 245 |
| Python 3.14 preliminary pytest passed / failed / skipped / errors | 703 / 0 / 12 / 92 | 700 / 8 / 13 / 93 |
| Warnings / statement coverage on preliminary run | 109 / 83% | 109 / 83% |
| Python 3.11.18 full pytest passed / failed / skipped | 780 / 0 / 27 | 787 / 8 / 19 |
| Python 3.11.18 warnings / statement coverage | 7 / 79% | 8 / 80% |

Commands used were npm ci, npm test, npm run lint, npm run build, ruff check, black --check, mypy app, and python -m pytest -q --show-capture=no --tb=line --cov=app. The preliminary backend run encountered Windows temporary-directory permission errors. A separate Python 3.11 environment was installed with both requirements-dev.txt and requirements-redis.txt for repeat measurements.

Disposable PostgreSQL 18 passed Alembic upgrade 0015, downgrade -1, upgrade head and current on the committed copy. The working copy passed upgrade 0015, upgrade 0016, downgrade -1, upgrade head and current. These checks used an empty outbox. At baseline, the 0016 downgrade dropped mail_deliveries and would lose queued and historical rows on a populated database. The guarded final implementation is described below. PostgreSQL 16 and Linux Docker runtime are UNVERIFIED. The Docker engine pipe was unavailable.

| Task | Priority | Status |
| --- | --- | --- |
| 1 Logout and session revocation | High | COMPLETED AND VERIFIED |
| 2 Durable email delivery | High | COMPLETED AND VERIFIED |
| 3 Duplicate blood requests | Medium | COMPLETED AND VERIFIED |
| 4 Duplicate certificate generation | Medium | PARTIALLY COMPLETED |
| 5 Security audit | High | COMPLETED AND VERIFIED |
| 6 Database performance | Medium | COMPLETED AND VERIFIED |
| 7 API contracts and pagination | Medium | COMPLETED AND VERIFIED |
| 8 Frontend bundle | Low | COMPLETED AND VERIFIED |
| 9 Docker | High | PARTIALLY COMPLETED |
| 10 Test gaps and quality | High | COMPLETED AND VERIFIED |
| 11 Backup and recovery | High | COMPLETED AND VERIFIED |
| 12 CI/CD | High | PARTIALLY COMPLETED |
| 13 Human runbooks and owner decisions | Prepare only | COMPLETED AND VERIFIED |

The 3.11 runs used separate temporary directories. The working run also enabled the PostgreSQL auth/concurrency fixture. Differences in skip counts include fixture availability. Six working-baseline failures involved enrollment and invitations. Two involved schema and retention documentation.

**Task 1.** The access token previously carried no reference to a refresh session. Updated auth/router.py, auth/deps.py and refresh_session_service.py to bind newly issued access tokens to their session and check the live rotation chain. The user selected legacy compatibility through original token expiry. Updated docs/setup.md. In tests/test_refresh_sessions.py, test_logout_invalidates_access_only_for_its_session failed with 200 in place of 401 before the change and passed afterward. The complete refresh_sessions, refresh_race and mail_outbox test files passed together (16 tests), including PostgreSQL and loopback Mailpit.

**Task 2.** The original populated downgrade discarded the outbox. The new PostgreSQL test failed before the change. The 0016 downgrade now locks the table and refuses rollback while any deliveries exist. docs/DISASTER_RECOVERY.md records the operator-selected paired restore. Replaced singleton-method patches in reset tests with isolated mail-service injection to prevent mock state leaking into enrollment/invitation tests. Updated schema and retention docs and current migration head references. The related seven test files passed together (41 tests), including populated downgrade refusal and row preservation. The empty-outbox downgrade described above was a baseline operation before this guard was installed.

**Task 3.** Two simultaneous POSTs on independent PostgreSQL connections returned different receipts before the change. Updated the public creation endpoint and blood request and hospital repositories to serialize submissions using the hospital row lock and reuse an exact validated submission for two minutes. The existing due-date index supports the lookup. No new columns were needed. tests/test_blood_requests.py verifies identical receipts, one delivery intent, changed request details and resubmission after the window. The blood request and request transition suites passed together (20 tests).


## Additional implementation and verification

Task 4 introduced revision 0017, adding a unique nullable operation key to the existing audit ledger. Certificate generation reserves the filename durably before rendering and serializes on the donor row. The request-close outbox shares the operation identity. Retry returns the original filename and delivery receipt after mail cleanup. Explicit authorized reissue uses a caller-provided UUID. A failed render retains a recoverable reservation. Historical certificates lack sufficient operation fields for retrospective identity reconstruction. The final receipt, interrupted-render and PostgreSQL concurrency regressions passed. The broader certificate, mail, transition and security run passed 88 tests with two skips before the additional recovery tests.

Task 5 reviewed token and cookie checks, role dependencies, query construction, output escaping, paths and certificate reads using the existing security suites and targeted source searches. No Burp MCP tool was available. npm audit initially reported three advisories, including critical cross-spawn and high react-router findings. The compatible lockfile update reported zero vulnerabilities. The pinned Python advisory audit reported no known vulnerabilities. These scans concern the package sets and provide no final image scan evidence.

Task 6 bounded new-request administrator lookup in SQL by ADMIN_NOTIFY_MAX_RECIPIENTS, with stable ID ordering. Delivery fetches only persisted recipient IDs. Previously seven eligible administrators in the recipient-cap fixture were loaded before slicing to three. The new query limits retrieval to three. No new index was added. A sustained latency comparison is UNVERIFIED.

Task 7 added postcode search, validated server sorting and server pagination to the blood-bank directory, preserving existing city/search parameters. Added typed pagination envelopes and typed aggregate models, plus next_page/prev_page metadata. The frontend fetches each filtered page from the complete directory and keeps its input mounted during requests. The API test failed before the new contract and then passed. The OpenAPI snapshot was regenerated and its six tests passed.

Task 8 split page imports through React.lazy and Suspense. The final entry bundle measured 260.30 kB against 558.02 kB in the working baseline and 557.25 kB in the committed baseline. Production build, lint and 62 unit tests passed. The affected browser files passed 19 tests after correcting assertions for server search and recorded relay acceptance.

Task 9 validated base and development Compose with config --quiet. The existing release/staging model checker passed with synthetic immutable image references and no release build directives. Deployment, Redis and context checks formed part of a 96-pass infrastructure suite. Docker Engine, Linux container builds, volume ownership and restart recovery remain UNVERIFIED.

Task 10 replaced the deprecated Pydantic Config classes in the shared schema and auth schemas with ConfigDict. An intermediate full Python 3.11 run passed 800 tests with 19 skips and four warnings, compared with eight failures in the working baseline. Browser assertions now examine the positional SMTP code, server search round trip and successful relay accounting. New tests retain the expected rejection and security checks. Final quality comparisons and final full reruns are recorded below when completed.

Task 11 inspected the coordinated database/certificate backup, archive integrity, maintenance wrapper and isolated restore tooling. With PostgreSQL and GnuPG on PATH, all four recovery tests passed using synthetic clusters and keyrings. Added an explicit-period archive-retention command with preview by default. It applies only to recognized expired encrypted archives and skips links. No existing archive was deleted. Off-site storage, approved periods and absent-receipt erasure replay remain human verification tasks.

Task 12 parsed ci.yml, verified contents:read permissions and full SHA pins for third-party actions. Existing workflows include backend, frontend/browser, quality, dependency, container and secret gates. Hosted execution, branch rules and provider settings remain UNVERIFIED. actionlint was unavailable. No deployment workflow was triggered.

Task 13 added the owner decision register, Linux staging verification plan and manual action list. Expanded the history scrub document with named owners and exact mirror/filter/review commands. These documents are PREPARE ONLY. No history rewrite or provider operation was executed.

## Verification limitations

The local PostgreSQL installation is version 18, so all PostgreSQL 16 and Linux-specific evidence remains UNVERIFIED. The Docker engine pipe was absent. Provider delivery and DNS/TLS checks require the owner-run staging plan. The current test copies contain synthetic settings and exclude the operator .env. Initial sandbox permission failures and missing Chromium prevented those early runs from establishing pass evidence. Later reruns used private temporary directories and the downloaded pinned browser.


## Intermediate checks, superseded by the final evidence below

- Complete Chromium suite passed 43 tests, skipped the HTTPS proxy journey once, and reported 13 third-party Python 3.14 warnings.
- Final frontend unit suite passed 62 tests with zero failures/skips, lint passed, and production entry stayed at 260.30 kB.
- Python 3.11 quality comparator passed with zero additions in all three tools. Its counts are 549 to 532 Ruff findings, 2391 to 2288 Black findings and 245 to 239 mypy findings.
- Backend wheel packaging succeeded.
- Python dependency advisory scan reported no known vulnerabilities. The source snapshot and local assistant files each passed a redacted Gitleaks scan.
- All four encrypted recovery tests passed with PostgreSQL and GnuPG enabled.
- Request-linked certificate identity received an additional regression. It failed when changed rendering details created another file. Identity now uses the donor/request pair and requires an explicit reissue UUID to create a replacement.


## Changed-file groups and boundaries

| Task | Files reviewed or changed for this run |
| --- | --- |
| 1 | app/api/auth/router.py, app/api/auth/deps.py, app/services/refresh_session_service.py, tests/test_refresh_sessions.py, docs/setup.md. Existing frontend session/http/auth changes and race tests were retained and verified. |
| 2 | migrations/versions/2026_12_01_0016_mail_outbox.py, app/services/mail_outbox.py, tests/test_mail_outbox.py, reset test/browser mail-service injection, docs/database.md, docs/DATA_RETENTION.md, docs/DISASTER_RECOVERY.md. Existing outbox model, transport, reconciliation and scheduler changes were retained. |
| 3 | app/api/v1/blood_requests.py, app/repositories/blood_request.py, app/repositories/hospital.py, tests/test_blood_requests.py. |
| 4 | app/models/audit.py, migrations/versions/2026_12_03_0017_certificate_operations.py, app/api/v1/certificates.py, app/services/certificate_service.py, app/services/certificate_delivery.py, app/services/mail_outbox.py, app/services/erasure_service.py, app/api/v1/blood_requests.py, tests/test_certificates.py, tests/test_certificate_lifecycle.py. |
| 5 | frontend/package-lock.json and the auth, certificate and migration regression files above. Existing source security checks were retained. |
| 6 | app/repositories/admin.py, app/api/v1/blood_requests.py, app/services/mail_outbox.py. Existing recipient-cap regression retained. |
| 7 | app/schemas/common.py, app/api/v1/analytics.py, app/api/v1/admins.py, app/api/v1/donors.py, app/api/v1/hospitals.py, app/api/v1/blood_requests.py, app/repositories/hospital.py, frontend/src/pages/BloodBanks.jsx, tests/test_hospitals.py, tests/browser_directory.py, tests/contract/openapi_snapshot.json. |
| 8 | frontend/src/App.jsx. No styling changes introduced. |
| 9 | Existing Dockerfiles/Compose/context tests validated. docs/setup.md now identifies Node 24 and PostgreSQL 16. Container runtime validation remains unavailable. |
| 10 | Shared/auth ConfigDict updates and the regression files above, plus tests/browser_phase4_admin.py, tests/browser_phase4_feedback.py and tests/browser_phase4_requests.py. |
| 11 | scripts/prune_recovery_archives.py, tests/test_archive_retention.py, docs/DISASTER_RECOVERY.md. Existing backup and recovery tooling retained. |
| 12 | .github/workflows/ci.yml now selects all browser tests and installs checksum-pinned Mailpit. YAML and shell blocks validated. Human setup recorded in MANUAL_ACTIONS_REQUIRED.md. |
| 13 | docs/HISTORY_SCRUB.md, docs/STAGING_VERIFICATION_PLAN.md, docs/OWNER_DECISIONS.md, MANUAL_ACTIONS_REQUIRED.md. Completion covers document preparation only. |

All completed code statuses refer to the stated local commands and their supported environment. Linux/PostgreSQL 16/provider limits remain UNVERIFIED. Task 4 retains the historical-operation limitation. Tasks 9 and 12 retain runtime/hosted limits. Final test completion is recorded separately.


## Full verification before the interruption follow-up

The final complete Python 3.11 command was python -m pytest -q -ra --tb=line --show-capture=no --cov=app, with the isolated auth PostgreSQL URL and Mailpit fixture enabled and the runtime Maps URL restricted to loopback. It passed 804 tests, failed zero, skipped 19, and reported zero warnings in 266.95 seconds. Statement coverage was 80% (4323 statements, 877 missed). This supersedes the intermediate warning and coverage measurements above.

The committed-baseline quality command python scripts/check_python_quality.py PATH_TO_0015 passed with zero additions. Counts were Ruff 547 to 517, Black 2233 to 1995, and mypy 201 to 201. The new typed outbox signatures and exact-one-row retrieval remove inherited typing regressions. The full Ruff comparison including tests was 667 committed / 672 working to 626 current with zero additions. The separate tests-only Black comparison was 5202 to 5105 findings with zero additions. Existing raw tool findings remain visible.

A legacy certificate job without a recorded donation date reproduced uncertain instead of failed. It now reaches a terminal failure before SMTP or file generation. The related auth, certificate, enrollment, request transition and outbox suite passed 50 tests. The conditional mail claim uses UPDATE RETURNING to verify its single-row result.

The final CI environment uncovered 18 validation-test failures caused by inheriting the loopback Maps URL into production-validation fixtures. Explicit settings in those offline fixture objects preserve the application's strict production URL checks. The related configuration/deployment/doc suite passed 88 tests, followed by the complete 804-pass loopback-profile run.

The query measurement test recorded [7, 7] administrator rows before and [3, 3] after, with one email to three recipients. The before assertion failed and the after assertion passed. All nine request-abuse tests then passed.

Additional profiles passed 16 clean/historical migration tests, 20 scheduler/schema/transaction tests with one POSIX-only skip, all four encrypted recovery tests, all 96 infrastructure checks except the initial separately-restored GnuPG skip, and the authenticated shared Redis account-counter test. Infrastructure-related skips in the main profile were exercised separately. The remaining backend platform gaps are Windows-invalid filenames, symlink privilege and POSIX SIGTERM handling.

Final dependency checks found zero npm vulnerabilities and zero vulnerable or skipped packages among 64 installed Python packages. The pinned Linux Mailpit archive's SHA-256 matched official release metadata and its executable entry was present. CI now installs this fixture and selects all browser test files. Workflow YAML, every run block via bash -n, permissions and action SHA formatting passed. Linux hosted execution remains UNVERIFIED.


## Final browser and infrastructure closure

The complete target Python 3.11 browser command selected tests/browser_*.py with the final production build, pinned Chromium and native loopback Nginx/OpenSSL. It passed all 44 tests with zero failures, skips or warnings in 138.36 seconds. The old Nginx cache's execution permissions were resolved using an identical binary copy in this run's temporary directory. The restored HTTPS fixture initially expected the old page_size=200 URL. Updating that exact expectation to the new server-pagination contract retained its security assertions, and the isolated HTTPS rerun passed before the complete 44-pass run.

The additional PostgreSQL profile passed 20 tests with one POSIX-only skip. The shared account-counter test passed against its own authenticated Redis process. Together with the 16 migration and four recovery tests, these restored the infrastructure cases skipped by the main profile. Three genuine backend platform gaps remain UNVERIFIED on Windows: invalid filename characters, symlink privilege and POSIX signals.

The final resolved-environment audit checked 64 packages with zero vulnerable or skipped packages. npm's final audit reported zero vulnerabilities in every severity. Final code changes have no new findings relative to the committed revision, including the inherited outbox work. Existing baseline style/type findings remain technical debt.

No repository file was deleted. Runtime file removals occurred only within synthetic test fixtures, including the new retention test. All source changes remain uncommitted on development.


## Final migration and retention entry-point checks

The server independently reported PostgreSQL 18.4. A fresh disposable database upgraded to 0017. With one synthetic certificate reservation inserted, downgrade to 0016 failed and preserved both its row and the 0017 version. After removing only that synthetic row, downgrade, re-upgrade and Alembic schema check passed.

The retention CLI preview reported one eligible synthetic archive without removing it. The explicit apply command then removed that one fixture. Existing application data and backups were untouched.

Evidence copies and logs are retained under %TEMP%/lc-final-55ff81c0778d41afa9da7a0f88609893. The committed and initial working copies are 0015 and 0016. Final command logs include complete-final.log, all-browser-verified.log, release-quality-verified.log, migrationfinal.log, pg-all-enabled.log, recoverygpg.log, rows-before.log and rows-related.log. Dependency reports are resolved-python-audit.json and npm-final-audit.json.

## Certificate interruption follow-up

Three new regressions failed before the final certificate change. Cancelling either image or placeholder generation released the caller while its thread still wrote the file. A crash after publishing a hard link but before removing its temporary alias prevented a retry from reusing the completed file. Certificate generation now shields its worker Future and waits for completion before propagating cancellation, including repeated cancellation. It preserves the reservation context in the worker. Recovery removes only a matching regular temporary alias inside the managed output directory. The separate external-hardlink regression still rejects that file without changing its bytes.

All nine lifecycle tests passed. The complete browser repeat passed all 44 tests with zero failures, skips or warnings in 264.31 seconds. The quality repeat passed with zero new findings: Ruff 547 to 517, Black 2233 to 1995, mypy 201 to 201. Broad Ruff including tests passed with 667 to 626 findings and zero additions. Wheel rebuilding and integrity validation passed with 83 entries, the final certificate source, and no credential or generated-data paths. The strict redacted source scan used an empty fingerprint ignore file and ignored inline suppression comments; it found zero leaks.

The first complete backend repeat encountered a stopped disposable PostgreSQL cluster and was interrupted to repair that fixture. The original port denied socket binding. Restarting the same isolated cluster on a newly allocated loopback port recovered it successfully. That interrupted repeat is not pass evidence. The complete repeat after fixture recovery is recorded below.

Follow-up logs are cancellation-red.log, cancellation-green.log, browser-cancellation-final.log, quality-cancellation-final.log, broad-ruff-recovery-final.log, wheel-recovery-final.log, wheel-integrity-final.log and strict-recovery-final-scan.json.

The expanded test-format comparison reproduced interleaved Black diff headers and false additions in unchanged files. With one output worker it reported 5202 reference findings, 5105 current findings and zero additions. scripts/check_python_quality.py now explicitly selects one Black worker so the CI comparison attributes each diff to its file deterministically. No unrelated tests were reformatted to address this tool-output issue. The working-baseline comparator also passed with zero additions: Ruff 549 to 517, Black 2391 to 1995, mypy 245 to 201.

## Final closure evidence

The final complete backend repeat passed 808 tests, failed zero, skipped 19 and reported zero warnings in 972.26 seconds. Coverage was 80% (4355 statements, 881 missed). The command was python -m pytest -q -ra --tb=line --show-capture=no --cov=app --cov-report=term, using the recovered disposable PostgreSQL auth fixture and loopback Mailpit. Every application and migration Python syntax tree matched the checkout. The final strengthened query-count assertions were exercised separately in their complete nine-test suite, which passed. This supersedes the earlier 804-pass measurement for final application behavior. Logs are complete-recovery-final.log, performance-assertions-final.log and test-source-match-final.log.

The deterministic final quality gate passed against the committed copy with zero additions: Ruff 547 to 517, Black 2233 to 1995 and strict mypy 201 to 201. See quality-deterministic-final.log. The working-copy comparison also passed, as recorded above. The final complete browser repeat passed 44 tests without skips or warnings. Frontend unit, lint and production build evidence remains 62 passing tests and a 260.30 kB entry bundle. Source changes after those frontend checks were confined to backend recovery, the quality comparator and documentation.

The 19 main-profile skips remain explicitly listed in the backend log. Supplemental PostgreSQL, Redis and encrypted recovery runs covered the available infrastructure cases. Windows-invalid filenames, symlink privilege and POSIX SIGTERM remain UNVERIFIED on this host. PostgreSQL 16, Linux container builds/runtime, hosted CI, real providers and owner decisions remain the documented staging and human gates. Task 4 remains partial for historical operation mapping. No production-readiness approval is claimed.

The disposable PostgreSQL cluster was stopped cleanly after final verification. No owned Nginx processes remained. Evidence directories and both original baseline copies were retained.
