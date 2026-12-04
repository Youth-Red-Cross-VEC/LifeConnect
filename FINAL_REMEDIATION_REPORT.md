# Final remediation report

Deployment readiness remains conditional on the Linux staging plan and owner actions. Local code and build checks have improved over the preserved working baseline. Production approval remains blocked by the historical exposure incident and unverified target infrastructure.

## Baselines and scope

The comparison commit is development at 68969d2, with migration head 0015. The working baseline included the existing uncommitted auth, email, migration 0016 and test changes. Both were copied outside the checkout and measured independently. Existing changes were retained. This run adds migration 0017. All changes remain uncommitted.

| Measurement | Committed baseline | Working baseline | Verified result |
| --- | --- | --- | --- |
| Backend Python 3.11 | 780 passed, 27 skipped, 7 warnings | 787 passed, 8 failed, 19 skipped, 8 warnings | 808 passed, zero failed, 19 skipped, zero warnings |
| Statement coverage | 79% | 80% | 80% (4355 statements, 881 missed) |
| Frontend unit tests | 61 passed | 62 passed | 62 passed, zero failures/skips |
| Frontend lint/build | Passed | Passed | Passed |
| Minified entry JavaScript | 557.25 kB | 558.02 kB | 260.30 kB |
| Ruff, gate scope | 547 | 549 | 517, zero additions against either baseline |
| Black, gate findings | 2233 | 2391 | 1995, zero additions against either baseline |
| Strict mypy | 201 | 245 | 201, zero additions against either baseline |

Baseline fixture availability differed. PostgreSQL variants and Mailpit were enabled for working/final focused runs. Earlier Python 3.14 runs encountered sandbox temporary-directory errors and supply no clean baseline evidence. The Python 3.11 repeats are the primary comparison.

## Code and security fixes

- Newly issued access tokens carry their server session identity. Logout revokes that rotation chain and its access tokens. Concurrent sessions stay independent. Legacy access tokens retain their original expiry by the user's rollout decision. The frontend's persistent pending-logout behavior is covered by its existing auth tests.
- Durable mail intent is written with the business transaction. Conditional claims, bounded exponential retry, attempt accounting and terminal outcomes survive restart. Stable Message-IDs and explicit reconciliation handle uncertain relay acceptance. Ambiguous relay outcomes require evidence before another submission.
- Migration 0016 refuses a populated downgrade, protecting pending deliveries and delivery evidence. Revision 0017 similarly refuses to remove populated certificate operation reservations.
- Identical public requests are serialized at the hospital row and reuse a receipt within two minutes. Different inputs and submissions after that window remain separate. Notification intent is created once.
- Certificates reserve a unique operation and filename before rendering. Concurrent retries share that reservation. Request-linked identity uses the donor/request pair. Certificates without a request use donor/date/location. An explicit reissue UUID identifies a replacement and its retries. Successful email cleanup retains the original receipt. Cancellation waits for publication before releasing the caller's transaction lock. Retrying interrupted publication safely removes the matching owned temporary hard link. Historical audit records lack sufficient fields to reconstruct older operation identity.
- Compatible lockfile updates resolved three npm advisories, including critical cross-spawn and high React Router findings. The patched npm audit reported zero vulnerabilities. The resolved Python 3.11 environment audit checked all 64 installed backend, development and browser packages, with zero vulnerable or skipped packages.
- Existing auth, authorization, injection, output escaping, certificate path, rate-limit and deployment security checks were rerun locally. Burp MCP was unavailable. Package and source checks provide no final container-image scan evidence.

## Queries, contracts and frontend

Administrator notification retrieval is now capped in SQL and delivery fetches only the persisted recipient IDs. The measured seven-admin fixture loaded [7, 7] rows in the two lookups before the fix and [3, 3] afterward, reducing total rows returned from 14 to 6. It retained one notification to three recipients. The strengthened regression failed on the preserved working baseline and passed on the final code. Sustained latency and multi-worker capacity measurements remain UNVERIFIED.

The directory uses server postcode/search/city filtering, validated sorting and pagination, with stable ID ordering and next/previous metadata. Typed aggregate and pagination schemas are reflected in the regenerated OpenAPI snapshot. The frontend preserves search focus while fetching matching pages. Route-level lazy loading reduced the entry bundle by 297.72 kB from the working baseline.

## Verification and operations

The complete target Python 3.11 Chromium run passed all 44 journeys with zero skips and warnings, including a repeat after the certificate cancellation fix. This includes real loopback Nginx/Uvicorn HTTPS, secure cookies, refresh/logout, certificate downloads, security headers and privacy markers. The old Nginx cache had execution permission problems. An identical verified copy in the temporary test directory restored execution. The HTTPS test's directory URL was updated to assert the new pagination contract. Earlier Python 3.14 runs reported 13 visible third-party deprecation warnings. Publicly trusted DNS/TLS and the Linux edge remain UNVERIFIED.

The infrastructure run passed 96 tests with one initial GnuPG-related skip. Supplying PostgreSQL and GnuPG on PATH then passed all four encrypted recovery tests. These drills used synthetic data, temporary keyrings and disposable clusters. The retention command previews recognized expired encrypted archives by default and requires an explicitly approved period plus --apply for deletion. No existing archive was deleted.

Base, development, staging and immutable release Compose models validated. The release model contained no build directives and used synthetic digest references. Docker Engine was unavailable. Linux image build, inter-container networking, volume ownership and restart checks remain UNVERIFIED. Backend wheel packaging and integrity checks succeeded. All 83 wheel entries passed archive integrity validation, with no credential or generated-data paths.

Workflow YAML, every shell block, read-only permissions and third-party action SHA pins passed local checks. CI now selects every browser regression and installs checksum-pinned Mailpit for its integration fixture. The official Linux archive hash and executable entry were verified locally. The quality comparator uses one Black writer to prevent interleaved diff headers from producing false file-level findings. CI's loopback Maps setting exposed ambient environment leakage in production-validation test fixtures. Pinning the settings used by those validation-only cases retained the runtime validator and repaired the 18 failing cases. The final complete suite passed under that loopback environment. actionlint, Linux binary execution and hosted workflow execution remain UNVERIFIED. [Mailpit release](https://github.com/axllent/mailpit/releases/tag/v1.34.0)

## Dependencies and data safety

No new runtime dependency was added. Frontend lockfile changes select compatible patched versions. Python 3.11 and its declared development/Redis requirements were installed only in a temporary environment. Chromium was downloaded into the temporary test area.

The redacted source snapshot scan and separate local assistant-file scan passed. These scans do not establish containment of historical personal data. No history rewrite, commit, push, branch creation or live-data restore occurred.

## Remaining risks and owner work

PostgreSQL verification used local version 18.4. PostgreSQL 16, Linux process signals, the Docker engine, trusted staging HTTPS, real providers, fonts, quotas, alert delivery and off-site recovery require the owner-run staging plan. The 19 skips in the main backend profile were supplemented with PostgreSQL, authenticated Redis and encrypted recovery runs. The three remaining backend platform gaps are Windows-invalid filenames, symlink privilege and POSIX SIGTERM handling.

Historical exposure containment, credential response, privacy/retention approvals, legacy donor disposition and clinical workflow decisions remain open. The quality comparator passed against both the user-selected working baseline and the committed revision. Existing type/style debt remains. Standalone broad Ruff, Black and strict mypy retain baseline findings, while the no-regression gates pass. The additional full Ruff comparison includes tests and decreased from 667 committed / 672 working findings to 626, with zero additions. The single-writer tests-only Black comparison decreased from 5202 to 5105 findings with zero additions.

See FINAL_REMEDIATION_PROGRESS.md for command-level results, FINAL_REMEDIATION_BACKLOG.md for each LC item, MANUAL_ACTIONS_REQUIRED.md for human tasks, and the three owner/staging/history documents for prepared procedures.

The final backend repeat passed 808 tests with 19 skips, zero failures and zero warnings in 972.26 seconds. All application and migration Python syntax trees matched the checkout. The stronger query-count assertions were verified separately in their nine-test suite. A stopped disposable database interrupted the preceding repeat; restarting that same cluster on a new loopback port restored its PostgreSQL fixtures. The interrupted run supplies no pass evidence.
