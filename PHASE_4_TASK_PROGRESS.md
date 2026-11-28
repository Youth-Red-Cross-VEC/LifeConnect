# Phase 4 task progress

Started 2026-11-28. Scope currently authorized: initial review and Tasks 1–9. User approved each task after the preceding handoff.
All edits must remain local and uncommitted on the existing development branch.

## Repository gate and prior review

- Branch: development; HEAD and origin/development: f3763320cb2e22369de41e8ce7f479577f6a8a4c.
- Live `git ls-remote origin refs/heads/development` returned the same hash after a sandbox-blocked attempt and approved read-only retry. `git rev-list --left-right --count development...origin/development`: 0 0.
- `git merge-base --is-ancestor <commit> HEAD` exited 0 for Phase 1 cf74a9c181e2428fcd965328756edb5f5d83bb48, Phase 2 efe4d16d20871d34e6d3af8678460653adf79a3a and Phase 3 0d0189d189248f3e7b3ff8b7f8b48fba92936f48.
- Initial working tree: no tracked edits; existing untracked .claude/ preserved.
- Reviewed phase completion reports and PHASE_3_GIT_INTEGRATION_REPORT.md. The integration report supersedes stale branch/uncommitted statements in earlier reports.
- Architecture: React/Vite, shared fetch client, memory-only bearer tokens, HttpOnly refresh cookies; FastAPI, SQLAlchemy, purpose-bound persistent OTPs and rotating refresh sessions. Registration requires verified mailbox ownership. Password resets consume codes and revoke sessions transactionally. Server dependencies enforce account status, token version, role and ownership.
- Existing backlog retained: owner-led historical data incident; Docker builds/scans; deployed TLS/proxy, Redis, real SMTP, reCAPTCHA and Maps; privacy/retention approvals; strict backend tooling debt; production storage/recovery checks. Prior integration used Python 3.14/PostgreSQL 18, not a complete Python 3.11/PostgreSQL 16 verification.

## Task 1 — Donor registration and authentication

Status: PARTIAL — local implementation and available checks pass; production-equivalent verification remains open. User subsequently approved Task 2.

Initial findings:
- Login ignores ProtectedRoute's requested destination.
- Registration delays navigation after success and re-enables submission while waiting.
- Donor logout hides failures, allowing a retained refresh cookie to silently restore a session later.
- Shared client can refresh again for a delayed old-token 401 after another request has rotated the token.
- Async form handlers rely on rendered disabled buttons rather than synchronous duplicate guards.
- Registration has no password-policy guidance or client policy validation; enrollment failures lose useful validation detail.

Plan: reproduce client/session bugs; fix auth navigation, duplicate submission and accurate failure feedback; add focused unit, API and browser regressions; execute checks and review security implications before stopping for approval.

Baseline commands/results:
- frontend: `npm.cmd test`: 34 passed, 0 failed/skipped.
- frontend: `npm.cmd run lint`: passed.
- `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_enrollment.py tests/test_donor_password_reset.py tests/test_refresh_sessions.py tests/test_session_revocation.py tests/test_session_origin.py tests/test_account_rate_limits.py tests/test_authorization_matrix.py tests/test_api_contract.py`: **96 passed, 1 skipped, 17 warnings in 35.33s**. Skip: shared Redis counter required an explicit disposable URI.

Fixes implemented:
- Donor sign-in returns to the requested donor route using internal router state and replaces the login history entry; other destinations fall back to the donor dashboard.
- Registration navigates immediately after confirmed creation, preventing the delayed second-submission window.
- Login, registration, reset-code requests and reset confirmation use synchronous in-flight guards in addition to disabled controls. Registration code input is disabled during submission.
- Registration displays password guidance, checks minimum character and maximum UTF-8 byte lengths, renders structured code-request errors safely, and clears stale code feedback when email changes. Server validation remains authoritative.
- Authentication inputs have useful autocomplete, email length bounds, and accessible error/status announcements.
- Refresh is shared by concurrent callers; delayed old-token failures reuse an already refreshed token. Refresh responses cannot overwrite a newer login or switch the account underlying an existing authenticated request. Account identity is rechecked after awaiting refresh.
- Logout clears local credentials immediately, waits for an outstanding rotation, revokes the resulting chain, deduplicates concurrent sign-out calls, and reports non-success HTTP responses. Late refresh responses cannot restore local credentials during logout.
- Donor logout distinguishes confirmed sign-out from unconfirmed server revocation and offers an explicit retry. Expired-session redirects display sign-in guidance.
- Two administrator consumer files were adapted solely for compatibility with the shared session client: catch logout rejection and display the correct sign-out/session-expiry message. Task 4 administrator management has not started.

Files added/modified:
- `PHASE_4_TASK_PROGRESS.md` (new).
- `frontend/src/pages/DonorLogin.jsx`, `RegisterDonor.jsx`, `DonorForgetPassword.jsx`, `DonorNewPassword.jsx`, `DonorDashboard.jsx` (logout only).
- `frontend/src/pages/AdminBase.jsx`, `AdminLogin.jsx` (shared-session compatibility only).
- `frontend/src/services/http.js`, `http.test.js`.
- `tests/test_enrollment.py`, `tests/browser_enrollment.py`, `tests/browser_phase4_auth.py` (new).
- Ignored local harness `venv/phase4_auth_verify.py` reuses the prior integration launchers with a selected test list. Its disposable service directories and logs remain ignored; they are not application sources or staged files.

Regression evidence and actual results (commands run from repository root unless noted):

1. Added three HTTP regressions before the fixes. Frontend `npm.cmd test`: **34 passed, 3 failed**. Failures reproduced redundant rotation, unnoticed logout rejection and logout racing refresh. After fixes all three passed. Three additional unit cases cover refresh versus a newer login, cross-account replay prevention and preservation of a new login while an old refresh fails. No prior assertions were removed or weakened.
2. Expanded isolated backend command:

   ```powershell
   venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_enrollment.py tests/test_donor_password_reset.py tests/test_refresh_sessions.py tests/test_refresh_race.py tests/test_session_revocation.py tests/test_session_origin.py tests/test_account_rate_limits.py tests/test_authorization_matrix.py tests/test_api_contract.py tests/test_recaptcha_enforcement.py tests/test_password_handling.py tests/test_otp_window.py
   ```

   **130 passed, 2 skipped, 18 warnings in 136.23s.** Skips: independent PostgreSQL refresh race and shared Redis counter, both executed in the next run. An earlier command also named nonexistent `tests/test_recaptcha.py` and `tests/test_otp_lockout.py`; pytest exited before running tests. The corrected filenames above were used without reducing assertions.
3. Disposable-service command:

   ```powershell
   venv/Scripts/python.exe venv/phase4_auth_verify.py tests/test_enrollment.py tests/test_donor_password_reset.py tests/test_admin_password_reset.py tests/test_refresh_sessions.py tests/test_refresh_race.py tests/test_session_revocation.py tests/test_session_origin.py tests/test_account_rate_limits.py tests/test_authorization_matrix.py tests/test_api_contract.py tests/test_recaptcha_enforcement.py tests/test_password_handling.py tests/test_otp_window.py tests/test_phase2_runtime_security.py tests/test_legacy_hash.py tests/test_security_regressions.py
   ```

   Initial sandbox run failed at PostgreSQL startup before pytest. The approved unrestricted retry used fresh loopback PostgreSQL 18 and Redis with synthetic settings: **191 passed, 0 skipped, 90 warnings in 61.81s; exit 0**. Log: `venv/phase4-auth-ud0dnc9e/pytest.log`. Harness stopped its services on exit. Default API fixtures remain isolated SQLite; the opt-in concurrency tests use PostgreSQL and shared-counter cases use Redis.
4. Frontend final `npm.cmd test`: **40 passed, 0 failed/skipped**. `npm.cmd run lint`: **passed**. An intermediate run found a missing Node `setImmediate` import in a new test; adding the explicit import fixed lint without changing configuration.
5. Frontend `npm.cmd run build`: **passed**, 108 modules, JavaScript 541.95 kB (gzip 131.86 kB), existing >500 kB chunk warning. The final application-code build preceded a subsequent test-only addition/import.
6. Browser command:

   ```powershell
   venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_auth.py tests/browser_enrollment.py tests/browser_donor_reset.py
   ```

   Final application-code run: **6 passed, 17 warnings in 84.93s**, log `venv/integration-browser-cvn3w3u9/pytest.log`. Covered donor login, wrong credentials, protected-route destination, immediate duplicate submits, failed logout and retry, expired-session feedback, network failure with retained input, enrollment with an invalid then valid OTP, and donor/administrator reset flows including expired codes, mismatch and direct-route/reload recovery. The successful enrollment case now submits twice in the same browser turn while retaining the exact original API-call-count assertion.

   Earlier browser runs: **1 failed, 4 passed** when the new login test blocked the build's configured Google script; corrected the harness with synthetic reCAPTCHA execution, then **5 passed**. Backend enforcement remains covered by fail-closed reCAPTCHA API tests. No live provider verification is claimed.
7. `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_auth.py::test_shared_logout_failure_is_handled_by_admin_consumer`: **1 passed, 17 warnings in 14.80s**. Log: `venv/integration-browser-o18chk3c/pytest.log`. Real synthetic administrator login and dashboard navigation, forced logout failure, accurate warning and no unhandled browser error. Together with the preceding run, seven browser cases passed; counts from earlier reruns overlap.
8. `venv/Scripts/python.exe -m ruff check --select E9,F63,F7,F82 tests/test_enrollment.py tests/browser_phase4_auth.py tests/browser_enrollment.py`: **All checks passed!**
9. `git diff --check`: **passed**. Git warns that the existing LF-style AdminBase file will become CRLF if Git later writes it; no whitespace error was reported.

Security review:
- Reviewed all modified sources and tests. No backend application code, API contracts, database models/migrations, cookies, rate limits, OTP budgets, account locks, origins, token versions, revocation or ownership dependencies changed.
- Six new client tests and three new API tests supplement existing controls. Browser tests use disposable accounts and synthetic mail/reCAPTCHA; the network-failure cases do not retry writes automatically.
- Backend tests cover wrong-purpose/expired/replayed codes, credential validation, inactive accounts, revocation, independent refresh races, account/IP throttling, server-side role/ownership enforcement, safe errors and unchanged OpenAPI contracts.
- No newly discovered critical security vulnerability. No credentials, live data, infrastructure, branches or Git history were modified. No commits, staging, pushes, stashes, merges, rebases or cherry-picks were performed.

Remaining issues and verification limits:
- Local interpreter is Python 3.14.5; PostgreSQL 18 is installed. Full Python 3.11/PostgreSQL 16 execution is unverified. Existing production SMTP/TLS, inbox delivery, reCAPTCHA, proxy and Redis deployment gates remain open.
- Reset requests intentionally return the same generic response for unknown accounts and background email failures. UI does not claim actual delivery; server-side delivery monitoring and a durable outbox remain prior operational debt.
- Whole-application backend/browser suites, all forms, all API mappings and five-width accessibility/responsiveness checks are scheduled under the later tasks, especially Task 9; not claimed complete here.
- Shared fetch requests currently rely on browser/provider timeouts. Explicit client request deadlines remain for Task 5/7 review; no write is automatically retried after a network failure.
- Registration still shows legacy prior-donation inputs while server-owned donation totals initialize to zero. Review their presentation under Task 2 history/data consistency; do not trust self-reported totals to alter verified donation history.
- Existing bundle-size warning and the cumulative Phase 1–3 remediation backlog remain open.

Final Task 1 verdict: **PARTIAL** for full production acceptance, with all executed local checks passing. Stop here for explicit approval; do not begin Task 2 automatically.

Final Git check: branch `development`, HEAD/origin/development/live GitHub tip all remain `f3763320cb2e22369de41e8ce7f479577f6a8a4c`; divergence `0 0`. Index is empty. Eleven tracked files are modified and the progress report/new browser module are untracked, alongside the untouched pre-existing `.claude/`. No additional branches were created; no changes were committed or pushed.

## Task 2 — Donor profile and account management

Status: PARTIAL — local fixes and available verification completed; production-equivalent checks and legacy preference reconfirmation remain open. User subsequently approved Task 3.

Git gate: development and live origin still match f376332; no divergence. Task 1 changes and existing .claude/ preserved.

Initial findings and plan:
- Dashboard silently ignores failed loads and allows edits to unsupported fields while omitting supported display-name/availability controls. Align with the existing API; keep blood group and unsupported personal fields read-only.
- Save does not adopt the canonical response, blank edits can be omitted, and duplicate submissions are not synchronously guarded. Add safe load/retry states, guarded saves and response synchronization.
- Privacy errors can expose raw network exception text, load failures have no retry, and submission lacks confirmation/duplicate guard. Fix donor-only privacy flow without changing review authorization or erasure semantics.
- Existing registration prior-donation controls imply that unverified totals are saved. Replace with an accurate note about server-recorded donation history.
- Investigate legacy shared personal/address rows and scheduled cooldown reactivation versus a donor's explicit pause. Add regressions before choosing necessary backend corrections.

Confirmed backend findings:
- Both new pre-fix regressions failed (2 failed, 17 warnings in 3.47s): own-profile edits changed another donor's shared legacy contact/address data, and scheduled cooldown reactivation overrode an explicit pause.
- Implemented transactional copy-on-write for shared legacy related rows, using FK reassignment rather than the legacy singular ORM reverse relationship; own-profile writes acquire the existing donor row lock.
- Added revision 0015 with a separate availability_paused flag, maintained through the existing is_available PATCH field and respected by scheduled reactivation. The donor response exposes the preference so the UI can distinguish it from a cooldown. Matching still checks donation dates; no medical policy changes.
- Migration/backfill/downgrade limitations documented in docs/setup.md. Existing unavailable records keep old behavior because their historical pause intent cannot be inferred.

Verification checkpoints (not final until the final-code runs complete):
- Baseline: `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_donor_update.py tests/test_donors.py tests/test_erasure.py tests/test_mass_assignment.py tests/test_eligibility_config.py tests/test_authorization_matrix.py tests/test_api_contract.py`: 84 passed, 18 warnings in 86.80s.
- After first corrections: profile/eligibility/erasure run: 14 passed, 19 warnings in 21.99s. Two legacy reverse-relationship warnings were corrected by avoiding ORM back-population during shared-row isolation.
- Profile/migration rerun: 7 passed, 1 skipped (PostgreSQL), 17 warnings in 30.07s; legacy relationship warnings absent.
- Initial eight browser journeys passed in 127.27s before the final changed-field/preference response refinements; final-code rerun pending.
- Frontend checkpoint: 43 passed, lint/build passed. Fatal Ruff and diff checks pass. Final-code verification in progress.

Fixes implemented:
- Profile loading now has pending/error/retry states and hides the unusable form until the own-profile read succeeds. Replaced silent/unhandled read failures with safe feedback and retained the existing cancelled-load guard.
- Enabled the supported display name, contact, address and notification preference updates. Blood group and unsupported personal fields are read-only; removed the unsaved blank medical editor. The API still rejects privileged/unknown fields and still keeps blood group immutable.
- Saves use only changed supported fields, include deliberate false/empty values, prevent same-turn duplicates, preserve valid inputs after errors, and adopt canonical server values and the updated display name after confirmed success. Display-name session metadata is only updated if the same account remains signed in. Text postal codes retain leading zeros.
- The notification checkbox reads availability_paused separately from cooldown state; a donor can pause while in cooldown. The existing is_available PATCH field remains the only write surface. Added the single boolean DonorResponse field deliberately to the OpenAPI snapshot; no methods, routes, request fields or authorization requirements changed.
- Added accurate donation-summary/cooldown guidance and a no-recorded-donation placeholder; removed registration controls whose self-reported donation totals/dates were never submitted or saved. No unverifiable donation totals are accepted.
- Donor erasure now confirms intent in a native accessible confirmation dialog, prevents duplicate submissions, clears password material after attempts, reports safe error text, offers read-status retry, and immediately adopts the server's pending receipt instead of issuing a redundant GET. Super-admin approval, ownership and durable removal remain unchanged.

Task 2 files added/modified (Task 1 edits remain preserved):
- app/api/v1/donors.py; app/repositories/donor.py; app/models/donor.py; app/schemas/donor.py.
- migrations/versions/2026_11_28_0015_donor_availability_pause.py (new).
- docs/database.md (regenerated); docs/setup.md (migration compatibility/backfill/rollback notes).
- frontend/src/pages/DonorDashboard.jsx; PrivacyErasure.jsx (donor flow only); RegisterDonor.jsx (unsaved donation-history controls only).
- frontend/src/services/donorProfile.js and donorProfile.test.js (new).
- tests/test_donor_update.py; tests/test_donor_availability_migration.py (new); tests/browser_phase4_account.py (new); tests/browser_erasure.py (accept the new confirmation, keep existing assertions); tests/contract/openapi_snapshot.json.
- PHASE_4_TASK_PROGRESS.md.

Final-code checks completed:
- Frontend final `npm.cmd test`: **43 passed, 0 failed/skipped**; `npm.cmd run lint`: passed; `npm.cmd run build`: passed, 109 modules, JS 543.45 kB (gzip 132.64 kB). Existing >500 kB warning remains.
- `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_donor_update.py tests/test_api_contract.py tests/test_erasure.py tests/test_eligibility_config.py --tb=short --show-capture=no`: **18 passed, 17 warnings in 28.38s**. Previous iteration: 17 passed, 1 new-test fixture failure caused by reading an ORM ID after an expected rollback. Capturing the request path first fixed it with every security assertion retained.
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_account.py tests/browser_erasure.py tests/browser_enrollment.py tests/browser_phase4_auth.py`: **8 passed, 17 warnings in 129.90s**, log venv/integration-browser-y9dpde2d/pytest.log. Real handlers with disposable SQLite and synthetic providers. Covered load/retry, read-only fields, structured validation and network errors, retained edits, normalized save responses, duplicate submissions, leading-zero postal code, persisted pause after reload, erasure cancellation/password rejection/submission, approval and session revocation, enrollment and Task 1 authentication regression journeys. Account/browser cases observed no unhandled page errors.
- `venv/Scripts/python.exe -m ruff check --select E9,F63,F7,F82 app/api/v1/donors.py app/repositories/donor.py app/models/donor.py app/schemas/donor.py migrations/versions/2026_11_28_0015_donor_availability_pause.py tests/test_donor_update.py tests/test_donor_availability_migration.py tests/browser_phase4_account.py tests/browser_erasure.py`: **All checks passed!**
- `git diff --check`: passed (existing line-ending conversion/global ignore sandbox warnings remain informational).
- `venv/Scripts/python.exe scripts/gen_db_docs.py`: regenerated docs/database.md; reviewed diff adds only the new column.

Broader disposable-service command:

```powershell
venv/Scripts/python.exe venv/phase4_auth_verify.py tests/test_donor_update.py tests/test_donors.py tests/test_erasure.py tests/test_mass_assignment.py tests/test_eligibility_config.py tests/test_authorization_matrix.py tests/test_api_contract.py tests/test_migrations.py tests/test_donor_availability_migration.py tests/test_upgrade_from_0004.py tests/test_schema_integrity.py tests/test_transaction_invariants.py tests/test_blood_request_abuse.py tests/test_session_revocation.py tests/test_docs_consistency.py tests/test_enrollment.py
```

Actual result: **133 passed, 1 failed, 32 warnings in 472.79s**, log venv/phase4-auth-txd9ix_b/pytest.log. No skips. The sole failure was the new test fixture's expired ORM ID described above, corrected and verified by the 18-pass final focused run. The broader command began before the final additive response-field refinement; its migration/transaction results are supplementary evidence, not a claim that this entire command passed on final code. Disposable PostgreSQL 18 and Redis were stopped by the harness.

Final corrected-code service rerun:

```powershell
venv/Scripts/python.exe venv/phase4_auth_verify.py tests/test_donor_update.py tests/test_api_contract.py tests/test_donor_availability_migration.py tests/test_transaction_invariants.py
```

**18 passed, 0 skipped, 17 warnings in 78.60s; exit 0.** Log venv/phase4-auth-y99k09wt/pytest.log. Includes populated SQLite/PostgreSQL 18 migration upgrades, downgrade/reapply and drift checks, shared-profile isolation/rollback, pause persistence/cooldown checks, API contract, and independent transaction cases. Standard API fixtures use isolated SQLite; opt-in database cases use disposable PostgreSQL 18. Services stopped afterward. No production migration or live database operation occurred. Counts overlap other focused runs and must not be summed as unique tests.

After the final signed-in-account guard for display-name metadata, reran frontend lint/build and `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_account.py`: **2 passed, 17 warnings in 30.23s**, log venv/integration-browser-zjh7hpky/pytest.log. These repeat two of the eight browser cases above, not two additional distinct journeys. Repeated final Node tests also passed all 43 cases.

Security review and limits:
- Shared-row regression verifies another donor's contact/address remain unchanged and get distinct owned rows after an edit. Failure-injection verifies cloned rows/FK changes and profile edits roll back together, retaining safe error IDs. The corrected implementation no longer triggers singular legacy reverse-relationship warnings.
- Explicit pauses survive scheduled reactivation; resuming cannot bypass date-based cooldown matching. Raw pause flags, account activation and donation counters remain rejected by the write schema. Existing authorization tests cover direct cross-donor reads/writes and role restrictions.
- Current password verification, erasure review authorization, session invalidation, retained donation totals and certificate removal queue are unchanged. No passwords, diagnosis fields, identifiers, new notifications or live data were added to logs.
- Python 3.11/PostgreSQL 16, deployed providers/storage and other Phase 1–3 operational gates remain unverified. The whole backend suite and broader responsive/a11y checks remain assigned to later Phase 4 tasks, not claimed complete here.
- Before rollout, apply 0015 and deploy matching frontend/API. Historical pause intent cannot be reconstructed from the old overloaded availability boolean; donor preference reconfirmation is an operational follow-up. A rollback that drops 0015 loses the explicit pause marker, so preserve preferences first.
- The existing API supports donation totals/latest date rather than a donor-facing itemized history; no new history endpoint or medical eligibility rules were invented. Unsupported identity/health corrections remain assisted workflows.

Final Task 2 verdict: **PARTIAL** for production acceptance; all final targeted local runs pass. The earlier broad checkpoint's single fixture failure is corrected and explicitly retained in the evidence above. No known new unresolved functional failure or newly discovered critical vulnerability remains in the reviewed Task 2 scope. Existing operational limits and unsupported assisted correction workflows are recorded above.

Final Git: existing development branch and HEAD remain f3763320cb2e22369de41e8ce7f479577f6a8a4c, matching origin/development and the final live `git ls-remote` result. Index empty; all Phase 4 work local/uncommitted. Pre-existing .claude/ and Task 1 improvements preserved. No new branches, commits, pushes, stashes, history changes or production operations. Task 3 not started; wait for explicit approval.

## Task 3 — Blood request creation and management

Status: PARTIAL — supported local workflows fixed and verified; existing capability gaps and production-equivalent verification remain open. Awaiting explicit Task 4 approval.

Git gate: existing development branch, HEAD/origin/live GitHub development all f376332; divergence 0 0. Prior changes and .claude/ preserved.

Initial findings:
- Pending list renders private detail fields absent from the summary schema; contact/address details are blank.
- Approval/decline accepts an error-shaped body without detail as success, and approval claims delivery when the server only queues notifications.
- Creation and administrator actions lack synchronous submission guards and confirmations. The certificate-close button bypasses required/minimum browser validation; inputs remain editable during closure.
- Hospital lookup failures are hidden as empty matches; search has no pending/retry feedback. Date-only deadline input submits midnight and cannot express same-day future needs.
- Lists display only their first API page and lack retry controls; detail reads lack retry.

Plan: fix creation/deadline/hospital lookup; use existing detail components; guard/confirm mutations and show only confirmed responses; add request-specific pagination/retry; preserve backend transition, ownership, transaction and matching controls; add regression tests and execute them before handoff.

Existing supported lifecycle: Pending → Approved or Declined; Pending/Approved/Not_Approved → Expired via scheduler; Approved/Expired → Closed. Closed/Declined terminal; legacy Ongoing has no supported transition. No cancellation or donor self-response API exists. Donor responses are recorded by administrators on close; notification contact remains the existing external workflow. Do not invent endpoints or allow new transitions.

Additional findings and fixes:
- The confirmation page showed hard-coded sample patient details even after real submissions. It now displays only the API receipt held in an in-memory route layout; patient information is excluded from URLs, history state and persistent browser storage. A reload/direct visit clearly reports missing receipt details rather than a fabricated success.
- Creation uses a datetime-local deadline converted to UTC, supports age 0 consistently with the server, bounds required units/text fields, prevents same-turn duplicates and preserves recoverable inputs. Ambiguous network failure warns against blindly resubmitting a non-idempotent create.
- Hospital search now distinguishes loading, empty and failed outcomes, offers explicit retry, rejects stale results, and uses keyboard-focusable selection buttons. Editing the name clears the selected hospital ID; the server still verifies hospital existence.
- Pending requests use the existing shared summary/detail components instead of reading absent summary fields. Approval/decline require confirmation, disable actions while active, reject error-shaped bodies and show the server's real queueing message. No claim of actual email delivery is made.
- Both close buttons are native submit controls, so required/date/unit constraints apply to both. Submitter identity selects certificate intent. Added associated labels, request unit bounds, a disabled fieldset, confirmation, duplicate guard, safe errors and explicit list reload; valid form inputs survive failures. Server-side donor, date, unit and transition validation remains authoritative.
- Added shared request pagination/retry using the existing page/page_size and limit/offset APIs for pending, ongoing, closed, expired and declined lists. Read-after-mutation refresh fills vacated page slots. Stable database ID tie-breaking prevents inconsistent page ordering for equal deadlines.
- Overdue approval was possible before the daily expiry job ran. Both the route and the atomic conditional update now enforce a future deadline before approval/notification side effects. The daily scheduler policy and transition table remain unchanged.
- New expiration cases reproduced an ORM synchronization failure for loaded datetime records (3 failed, 4 passed). Database-based `synchronize_session="fetch"` avoids Python date/datetime comparisons while keeping already-loaded statuses current. All existing expiration assertions remain intact.

Files added/modified for Task 3:
- app/api/v1/blood_requests.py; app/repositories/blood_request.py.
- frontend/src/App.jsx; pages/GenerateRequests.jsx; pages/BloodRequestConfirmation.jsx.
- frontend/src/pages/NewRequestsAdmin.jsx; OngoingRequestsAdmin.jsx; ExpiredRequestsAdmin.jsx; ClosedRequestsAdmin.jsx; DeclinedRequestsAdmin.jsx (request lifecycle only; Task 4 not started).
- frontend/src/components/CloseRequestForm.jsx; RequestDetails.jsx; RequestsTable.jsx; RequestPagination.jsx (new).
- frontend/src/hooks/useRequestList.js (new).
- frontend/src/services/bloodRequestForm.js and bloodRequestForm.test.js (new); services/api/bloodRequests.js; services/api/api.test.js.
- tests/test_phase4_requests.py and tests/browser_phase4_requests.py (new); tests/browser_api_security.py (new datetime input format plus stronger receipt assertions; original database assertions preserved).
- PHASE_4_TASK_PROGRESS.md. No Task 3 dependency, schema, migration, environment or API-contract change.

Commands and actual results (counts across runs overlap):
- Baseline `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_blood_requests.py tests/test_blood_request_dates.py tests/test_blood_request_abuse.py tests/test_request_status.py tests/test_request_transitions.py tests/test_transaction_invariants.py tests/test_api_contract.py --tb=short --show-capture=no`: **50 passed, 5 skipped, 31 warnings in 29.26s**. All skips required disposable PostgreSQL, subsequently exercised by the service run.
- New expiration regression command: `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_phase4_requests.py -k expiration --tb=short --show-capture=no`: **3 failed, 4 passed, 23 deselected, 17 warnings in 2.72s**, reproducing the loaded-row date comparison failure before the synchronization fix.
- After the fix, `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_phase4_requests.py tests/test_request_transitions.py tests/test_request_status.py tests/test_blood_request_abuse.py tests/test_blood_request_dates.py tests/test_api_contract.py --tb=short --show-capture=no`: **69 passed, 31 warnings in 23.23s**. Earlier checkpoint before adding the seven expiration cases: 62 passed in 21.64s.
- Final added stable-order test included in `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_phase4_requests.py --tb=short --show-capture=no`: **31 passed, 17 warnings in 29.35s**. Covers all 21 action/status combinations, all 7 expiration source statuses, both deadline guards and equal-deadline pagination.
- Disposable-service command:

  ```powershell
  venv/Scripts/python.exe venv/phase4_auth_verify.py tests/test_phase4_requests.py tests/test_blood_requests.py tests/test_blood_request_dates.py tests/test_blood_request_abuse.py tests/test_request_status.py tests/test_request_transitions.py tests/test_transaction_invariants.py tests/test_transactions.py tests/test_commit_before_response.py tests/test_authorization_matrix.py tests/test_api_contract.py tests/test_donor_update.py --tb=short --show-capture=no
  ```

  First run: **154 passed, 0 skipped, 31 warnings in 75.63s**, log venv/phase4-auth-_ockvzq4/pytest.log. After the final ID-ordering refinement/test, the identical command completed with **155 passed, 0 skipped, 31 warnings in 82.21s; exit 0**, log venv/phase4-auth-vizjq501/pytest.log. Disposable PostgreSQL 18 and Redis supplied opt-in transaction/migration fixtures; standard API fixtures use isolated SQLite. Services were stopped by the harness. No live data used.
- Frontend `npm.cmd test`: **46 passed, 0 failed/skipped**. Added payload/timezone/age tests and all five list pagination contract checks. Existing assertions were not weakened. `npm.cmd run lint`: passed. `npm.cmd run build`: passed, 112 modules, JS 545.11 kB (gzip 133.54 kB), existing >500 kB bundle warning.
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_requests.py tests/browser_api_security.py`: **5 passed, 17 warnings in 65.94s**, log venv/integration-browser-uimkyljy/pytest.log. Real handlers with disposable accounts; synthetic notifications/certificate queue. Covered lookup retry, newborn age, device-local-to-UTC conversion in Asia/Kolkata, invalid/recovered creation, duplicate guard, accurate private receipt and reload fallback, 26-row pagination, list/detail retries, error body refusal, one approval/broadcast/counter update, decline, Approved/Expired close, confirmation cancellation, both-button validation, preserved conflict edits and one donation/certificate-queue action.
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_donor_reset.py tests/browser_phase4_account.py`: **4 passed, 17 warnings in 73.53s**, log venv/integration-browser-fna6colg/pytest.log. Verified donor and administrator reset routing plus Task 2 profile/privacy journeys after the App route-layout change. Nine distinct browser cases passed across this command and the five request cases above.
- `venv/Scripts/python.exe -m ruff check --select E9,F63,F7,F82 app/api/v1/blood_requests.py app/repositories/blood_request.py tests/test_phase4_requests.py tests/browser_phase4_requests.py tests/browser_api_security.py`: **All checks passed!**
- `git diff --check`: passed; existing line-ending warnings remain informational.

Security review and remaining limits:
- Reviewed modified implementation and tests. Administrator authorization stays on the server. No donor-facing request listing or private-request lookup was opened. Registration/authentication, rate limits, reCAPTCHA enforcement, origin/cookie/session policies and safe public errors are unchanged.
- Conditional status updates, donor locking during close, single-transaction response/counter/audit writes and commit-before-background-work protections remain intact. Deadline validation was added to the approval update rather than replacing its compare-and-swap guard. No write is automatically retried after network/conflict failure.
- Matching retains exact blood-group, enabled-account, availability/pause and cooldown checks; medical compatibility/eligibility policies were not expanded. Certificates remain queued after close; generation, owner verification, private publication, relay acceptance and durable removal mechanisms are unchanged.
- No newly discovered critical vulnerability. Unsupported cancellation and donor self-response APIs remain an existing capability gap, explicitly documented above. API creation remains non-idempotent across distinct submissions/tabs; duplicate-click guards do not claim server-level content deduplication. Ambiguous submission failures require manual verification.
- Python 3.11/PostgreSQL 16 and live SMTP/reCAPTCHA/proxy/storage acceptance remain unverified. Local service tests use Python 3.14.5/PostgreSQL 18. Historical/privacy/deployment backlog remains cumulative. Full backend suite and comprehensive five-width/a11y checks remain scheduled for later tasks, especially Task 9.

Final Task 3 verdict: **PARTIAL**. All final executed checks pass for the supported workflows, with no known new unresolved functional failure or security regression. Existing cancellation/self-response capability gaps, server creation idempotency limits and production verification limits remain explicit; Phase 4 is not complete.

Final Git: development; HEAD, origin/development and live GitHub development remain f3763320cb2e22369de41e8ce7f479577f6a8a4c, divergence 0 0; index empty. All changes are local/uncommitted. Task 1/2 improvements and existing .claude/ preserved. No additional branches, commits, pushes, stashes, merges, rebases, cherry-picks, destructive Git commands or live infrastructure changes. Task 4 not started; wait for explicit approval.

## Task 4 — Administrator dashboard and management workflows

Status: PARTIAL — local supported workflows repaired and verified; production-equivalent verification remains open. Awaiting explicit Task 5 approval.

Git gate: development, HEAD/origin/live development f376332; divergence 0 0. Existing Phase 4 changes and .claude/ preserved.

Initial findings:
- Admin profile, donor list/detail and hospital detail pages are unconnected prop/callback placeholders. Several fields imply unsupported writes; password placeholders must not be displayed.
- Analytics maps nonexistent fields to zeros and displays static chart images as if live statistics. Dashboard greeting lacks a real profile; privileged erasure link is visible to ordinary admins.
- Hospital lists stop at 100 rows and lack search/paging/retry. Hospital creation re-enables submission during a delayed success redirect.
- Invitation registration is blocked behind issuing an invite in the same browser; no working account-role management UI despite existing protected APIs.
- Certificate generation accepts overly broad success shapes and can claim email delivery; download errors expose raw exception text. Existing certificate list/delete APIs have no management screen.
- Administrator sign-in ignores protected-route destination and lacks a synchronous submission guard. Query responses lack mutation guards and use only the first listing page.

Plan: connect the existing APIs with whitelisted payloads; correct metrics using actual response fields and live aggregates; add bounded paging/retry, confirmations and guarded mutations; make invitation redemption independently reachable; wire role/account management with server-authoritative restrictions; verify authorization, transactions, browser workflows and regressions before stopping for Task 5 approval. Task 3 blood-request fixes remain preserved.

Fixes implemented:
- Connected administrator profile, donor search/detail and hospital detail screens to the existing APIs. Shared record editing sends only changed, permitted fields and adopts the canonical saved response. Password placeholders were removed. Ordinary administrators can edit their own name/mobile; department remains super-admin-only. Donor profile and donation fields remain read-only to administrators; confirmed activation/deactivation uses the existing protected endpoints and revokes sessions as before. Hospital country remains read-only because the update contract does not support it.
- Dashboard now loads the actual administrator profile, preserves valid zero counts, rejects incomplete aggregates and exposes erasure review only to super administrators. Analytics uses real totals, blood-group aggregates and monthly request data instead of absent fields/static chart images. Live data is rendered as accessible tables using the existing palette and panels.
- Added reusable bounded collection pagination/retry to donor, hospital, account, certificate and query screens; search resets pagination. Added stable ID tie-breaking to donor/admin creation-time and hospital-name ordering. Existing server ordering, authorization and search escaping remain authoritative.
- Added account listing and super-admin invitation/role/status controls using existing endpoints. Sensitive mutations require confirmation, prevent duplicate clicks and refresh canonical data. Self-deactivation is disabled; backend last-super-admin safeguards remain enforced. Own-role changes clear the revoked local session. Public invitation redemption no longer requires the recipient to issue their own invitation first. An invitation API response has a message without a success flag; browser testing exposed and corrected the initial UI mismatch.
- Administrator login now prevents same-turn duplicate submissions, preserves safe protected-route destinations and shows registration/permission-change notices. Query replies prevent duplicates, preserve failed inputs, bound response length and reload saved data.
- Hospital creation redirects immediately after confirmed success; hospital removal offers cancellation and retains protected-reference conflict feedback. All new collection pages distinguish loading, failed and empty responses.
- Added administrator certificate listing/download/confirmed removal. Generation requires a real filename response and shows the server message without claiming inbox delivery; download-only generation uses the existing send_email=false option. Generation and download have synchronous guards and safe errors. Removal uses the existing durable-removal API and message.
- Browser ASGI transport serializes requests against its single shared SQLite AsyncSession. This is a fixture constraint; production sessions and independent PostgreSQL concurrency tests are unchanged. Existing browser assertions remain intact.

Files added/modified for Task 4 (previous task changes remain preserved):
- app/repositories/admin.py; donor.py (ordering only in Task 4); hospital.py.
- frontend/src/App.jsx; App.css; components/AdminRecordForm.jsx (new); AdminPagination.jsx (new); hooks/usePagedData.js (new).
- frontend/src/pages/AdminBase.jsx; AdminDashboard.jsx; AdminLogin.jsx; AdminProfile.jsx; AdminSignup.jsx; AnalyticsAdmin.jsx; ManageDonorsAdmin.jsx; ManageEachDonorAdmin.jsx; ManageHospitalDetails.jsx; ManageEachHospitalAdmin.jsx; AddNewHospital.jsx; QueryPageAdmin.jsx; GenerateCertificate.jsx; AdminAccounts.jsx (new); ManageCertificates.jsx (new).
- frontend/src/services/adminMetrics.js and adminMetrics.test.js (new); services/api/admin.js; donors.js; hospitals.js; certificates.js; api.test.js.
- tests/test_phase4_admin.py and browser_phase4_admin.py (new); tests/browser_donor_reset.py; PHASE_4_TASK_PROGRESS.md.
- No dependencies, backend routes, authentication settings, schemas or migrations added or changed for Task 4.

Verification so far (overlapping runs; final checks pending):
- Baseline: `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_admin_roles.py tests/test_admin_safeguards.py tests/test_hospitals.py tests/test_hospital_uniqueness.py tests/test_certificates.py tests/test_authorization_matrix.py tests/test_api_contract.py --tb=short --show-capture=no`: **98 passed, 1 skipped, 18 warnings in 41.48s**. Skip required opt-in PostgreSQL concurrency fixtures.
- Same command with `tests/test_phase4_admin.py` added: **101 passed, 1 skipped, 18 warnings in 89.76s**. Adds aggregate accuracy and tied-order pagination cases. PostgreSQL case subsequently exercised below.
- Disposable-service command:

  ```powershell
  venv/Scripts/python.exe venv/phase4_auth_verify.py tests/test_phase4_admin.py tests/test_admin_roles.py tests/test_admin_safeguards.py tests/test_admin_password_reset.py tests/test_hospitals.py tests/test_hospital_uniqueness.py tests/test_certificates.py tests/test_certificate_lifecycle.py tests/test_phase2_runtime_security.py tests/test_mass_assignment.py tests/test_authorization_matrix.py tests/test_api_contract.py tests/test_session_revocation.py tests/test_donor_update.py tests/test_search_escape.py --tb=short --show-capture=no
  ```

  **154 passed, 0 skipped, 19 warnings in 38.13s**, log venv/phase4-auth-efa584p1/pytest.log. Covers ordinary/super-admin restrictions, last-super concurrent changes, session revocation, safe errors/origins, certificate lifecycle/ownership, hospital uniqueness/reference conflicts, mass assignment and API contracts. Python 3.14.5/PostgreSQL 18/Redis, with standard API fixtures on isolated SQLite; disposable service harness cleans up its services. An earlier invocation misspelled tests/test_search_escape.py as tests/test_search_escaping.py and exited 1 without running tests (venv/phase4-auth-yyt6athn/pytest.log); corrected command above passed.
- Initial browser command `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_admin.py tests/browser_output_safety.py`: **1 failed, 7 passed, 17 warnings in 106.97s**, log venv/integration-browser-c724wdqu/pytest.log. Failure exposed the invitation success-shape mismatch; corrected UI and synthetic mail capture now use the actual message/keyword OTP contract.
- Additional login/query test initially failed only because a new locator matched both success and reload status messages (venv/integration-browser-0eag28vo/pytest.log: 1 failed, 7 deselected in 14.03s). Scoped the new assertion to its success message; rerun `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_admin.py -k login_destination`: **1 passed, 7 deselected, 17 warnings in 13.33s**, log venv/integration-browser-5jjnrq5e/pytest.log. Verifies unauthorized-route redirect, invalid credentials, duplicate login prevention, return to query screen, failed reply input preservation and exactly one successful retry.
- Frontend checkpoint `npm.cmd test`: **49 passed, 0 failed/skipped**; `npm.cmd run lint`: passed. Includes actual metrics/zero counts, protected account/certificate HTTP methods, payloads, credentials and all prior task regressions. Final build/lint/tests and browser results will be recorded below.
- Targeted fatal Ruff and git diff --check passed at checkpoint. Existing deprecation, bundle-size and line-ending warnings are documented; no existing assertions were removed or weakened.

Security review and remaining limits:
- Server authorization remains mandatory on every action. UI visibility uses the real server profile; forged role/status/invitation attempts are rejected by backend tests and browser direct-API assertions. No new private donor/certificate access is exposed. Record patches whitelist supported fields; admin-only donor status changes do not become donor-profile edit permissions.
- Existing cookie/origin/reCAPTCHA/rate-limit/account-lock/session-revocation policies and transaction locks are preserved. No automatic retry of writes. Search remains escaped; stable pagination adds deterministic ordering without changing filters.
- Certificate private storage, ownership checks, atomic publication and durable removal are untouched. Existing mail workflow removes stored certificates after relay acceptance; queued email is not confirmed inbox delivery, and a queued copy may subsequently cease to be downloadable. This lifetime behavior remains for Task 8 review; download-only generation can retain a downloadable copy. SMTP is synthetic in these tests.
- No new critical security vulnerability identified. No new unsupported role/profile privileges or status transitions introduced. Existing cumulative privacy/history/deployment backlog remains open.
- Python 3.11/PostgreSQL 16, live SMTP/reCAPTCHA, production proxy/TLS/Redis/storage and inbox delivery remain unverified. Five-width responsive/accessibility review and full integrated suite remain scheduled for Tasks 6/9. Existing bundle-size warning persists. Task 4 cannot certify production readiness.

Final verification:
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_admin.py tests/browser_output_safety.py tests/browser_phase4_requests.py tests/browser_phase4_account.py tests/browser_donor_reset.py`: **16 passed, 0 skipped, 17 warnings in 201.51s**, log venv/integration-browser-viok2mov/pytest.log. This run collected the seven administrator cases before the additional login/query case was added. Includes profile retry/422 recovery/whitelisted save, donor filtering/status confirmation/revocation, 26-hospital pagination/edit/create/deletion/reference conflict, super-admin role transitions/last-super protection/invitation redemption, ordinary-admin direct API denials, metrics retry/zero counts/live analytics, certificate generation failure/recovery/download/removal, stored-text DOM safety and prior donor account, request and password reset journeys. Browser page-error assertions remained enabled.
- The separate successful login/query case above brings distinct successful browser cases to **17**. Its initial test-only locator failure and correction are explicitly recorded above.
- After the final certificate wording refinement (`Generate Certificate` also accurately describes download-only generation; ambiguous network failures direct users to inspect the list before retrying), `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_admin.py -k certificate_generation`: **1 passed, 7 deselected, 17 warnings in 12.96s**, log venv/integration-browser-3317zfmp/pytest.log. Repeated case; not an additional distinct test.
- Final `npm.cmd test`: **49 passed, 0 failed/skipped**. Final `npm.cmd run lint`: **exit 0**. Final `npm.cmd run build`: **exit 0**, 118 modules, CSS 16.29 kB (gzip 4.39 kB), JS 553.91 kB (gzip 137.42 kB); existing >500 kB warning remains.
- Final `venv/Scripts/python.exe -m ruff check --select E9,F63,F7,F82 app/repositories/admin.py app/repositories/donor.py app/repositories/hospital.py tests/test_phase4_admin.py tests/browser_phase4_admin.py tests/browser_donor_reset.py`: **All checks passed!**
- Final `git diff --check`: **exit 0**, informational LF-to-CRLF warnings only. Reviewed all Task 4 implementation changes and added tests; no known new unresolved functional failure or security regression in the exercised paths. Full pytest suite, all-page responsive/a11y and production deployment checks have not been claimed by this task.

Final Task 4 verdict: **PARTIAL**. Supported local administrator workflows now pass available targeted tests. Python 3.11/PostgreSQL 16 and live-service verification remain open; no full Phase 4 completion claim is made.

Final Git gate: **development**; HEAD, origin/development and live GitHub development all **f3763320cb2e22369de41e8ce7f479577f6a8a4c**; divergence **0 0**; index empty. All modifications remain local and uncommitted. Existing branches, .claude/ and earlier Phase 4 changes preserved. No branches created, commits, pushes, stashes, merges, rebases, cherry-picks, history rewrites, destructive Git actions or production data changes. **Task 5 not started; wait for explicit user approval.**

## Task 5 — Form validation and error handling

Status: PARTIAL. Local implementation and available checks passed. Production-equivalent verification remains open.

Git gate: `development`, HEAD and both GitHub and tracking refs at `f3763320cb2e22369de41e8ce7f479577f6a8a4c`, divergence `0 0`. All three integrated phase commits remain ancestors. The initial sandboxed remote read could not connect. The approved read-only retry returned the matching SHA.

Initial findings:

- Registration required exactly ten unformatted phone digits even when the API accepts formatted numbers. The postal field used numeric input, where its regex did not apply and valid postal formats were unavailable. Several field limits were missing. The UI could request an enrollment code before detecting a weak password.
- Admin reset request and confirmation, donor query submission and donor search lacked synchronous duplicate guards. Admin erasure review also lacked a guard and displayed caught exception text as a status notice.
- Query and hospital creation lacked contract bounds. Some screens showed validation text without identifying the affected field. Password recovery treated any message-shaped response as a successful step. The public donor search offered a form against an admin-only API.
- Stalled API requests had no deadline. Generic HTTP error bodies could contain success-shaped fields and flows that showed generic errors could lose the server's reference ID.

Plan: audit each input against its backend contract, repair demonstrated mismatches and pending-state gaps, share validation display and a bounded HTTP deadline, then verify recovery and regressions with synthetic data.

Form audit:

| Form or control | Backend contract and Task 5 disposition |
| --- | --- |
| Donor and admin login | Shared auth LoginRequest. Matched email bounds, current password byte limit and preserved legacy password acceptance, CAPTCHA readiness and existing credential errors. |
| Donor enrollment and admin invitation redemption | DonorEnrollment and AdminCreate, with purpose-bound code endpoints. Applied password, contact and date checks, registration text limits, and string postal entry. Required checks, terms and valid code flow retained. Donor age is derived on the backend as before. |
| Donor and admin password recovery | PasswordResetRequest and PasswordResetConfirm. OTP entry remains a six-ASCII-digit local step, with authoritative verification on password submission. Added admin request/reset guards and status-aware failure handling for both roles. |
| Donor profile, administrator profile, hospital record | DonorUpdate, AdminUpdate and HospitalUpdate. Validate changed phone or postal fields while retaining previously authorized editable fields, existing values in unchanged legacy records and canonical save responses. |
| Hospital creation and admin invitation issuance | HospitalCreate and AdminInviteRequest. Aligned hospital text/postal limits and kept existing super-admin invitation and duplicate guard. |
| Blood request submission and closure | BloodRequestCreate and BloodRequestClose. Added supported phone, deadline, donor-list and closure date checks. Hospital selection, numeric ranges, request status handling and both native closure submit paths retained. |
| Donor support query and admin reply | QueryCreate and QueryReply. Check trimmed query minimum and contract limits, prevent duplicate donor submissions, preserve valid draft data and show truthful retry feedback. |
| Certificate generation and donor erasure | CertificateRequest and ErasureSubmission. Retained required record/date controls and existing limits. Use safe timeout text and preserve guard behavior. Erasure password clears after attempted submission by design. Admin confirmation adds a guard and safe failure feedback. |
| Donor search, admin donor search, admin hospital search, blood bank table filter | Existing bounded API searches and client-side bank filter. `/find-donors` offers the blood-request path to visitors and keeps authorized administrator search with a bounded input and an in-flight guard. Admin management lookups already apply server limits and paging. Bank filter stays local. |

Implementation review:

- Shared validation feedback maps known schema paths to readable labels. Unknown field names, raw email validation values and internal 500 response text are excluded. Public error details and the server's hexadecimal support reference are retained. HTTP failures cannot expose success fields to callers. Existing backend validation envelopes stay intact.
- A 30-second deadline applies to API requests including response bodies, refresh and logout. Abort ends frontend waiting. A write may have committed before the timeout, so ambiguous failures direct users to check the affected record before retrying. The existing one-time authentication refresh and replay is still limited to a confirmed HTTP 401 within the request deadline.
- Frontend validation complements authoritative backend checks. No server schema, authentication, permission, ownership, origin, rate-limit or transaction code changed. No new dependency or critical security finding.

Files added or modified in Task 5:

- `frontend/src/services/errors.js`, `formValidation.js` and `formValidation.test.js` (added), plus `http.js`, `http.test.js`, `requests.js` and `unwrap.js`.
- `frontend/src/components/AdminRecordForm.jsx` and `CloseRequestForm.jsx`.
- `frontend/src/pages/AddNewHospital.jsx`, `AdminAccounts.jsx`, `AdminForgetPassword.jsx`, `AdminLogin.jsx`, `AdminNewPassword.jsx`, `AdminProfile.jsx`, `AdminSignup.jsx`, `DonorDashboard.jsx`, `DonorForgetPassword.jsx`, `DonorLogin.jsx`, `DonorNewPassword.jsx`, `FetchDonors.jsx`, `GenerateCertificate.jsx`, `GenerateRequests.jsx`, `ManageEachHospitalAdmin.jsx`, `PrivacyErasure.jsx`, `QueryPageAdmin.jsx`, `QueryPageDonor.jsx` and `RegisterDonor.jsx`.
- `tests/browser_phase4_forms.py` (added), plus `tests/browser_phase4_auth.py`, `browser_phase4_account.py`, `browser_enrollment.py`, `browser_erasure.py` and `test_domain_validation.py`. Existing UI text assertions were updated to match the new feedback. Existing workflow assertions were retained, with more checks for invalid values and duplicate attempts.
- `PHASE_4_TASK_PROGRESS.md`.

Verification:

- Baseline `npm.cmd test`: **49 passed**. Baseline `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_domain_validation.py tests/test_password_handling.py tests/test_error_responses.py tests/test_query_ownership.py tests/test_hospitals.py tests/test_donor_password_reset.py tests/test_admin_password_reset.py tests/test_api_contract.py --tb=short --show-capture=no`: **73 passed, 17 warnings in 23.94s**.
- Expanded backend command:

  ```powershell
  venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_domain_validation.py tests/test_password_handling.py tests/test_error_responses.py tests/test_query_ownership.py tests/test_hospitals.py tests/test_donor_password_reset.py tests/test_admin_password_reset.py tests/test_api_contract.py tests/test_enrollment.py tests/test_donor_update.py tests/test_blood_request_dates.py tests/test_blood_request_abuse.py tests/test_admin_roles.py tests/test_certificates.py --tb=short --show-capture=no
  ```

  **120 passed, 1 skipped, 32 warnings in 120.76s**. The additional API regression asserts that three rejected query fields are reported without returning submitted values. The opt-in concurrent self-demotion case required `LC_AUTH_TEST_POSTGRES_URL` and passed in Task 4's disposable PostgreSQL 18 run. This run used isolated SQLite.
- `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_erasure.py tests/test_phase2_runtime_security.py tests/test_authorization_matrix.py --tb=short --show-capture=no`: **68 passed, 17 warnings in 60.25s**. Combined expanded and supplemental runs had 188 passing backend cases and one skip across disjoint test modules. Baseline results overlap.
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_forms.py tests/browser_enrollment.py tests/browser_donor_reset.py tests/browser_phase4_auth.py tests/browser_phase4_account.py tests/browser_phase4_requests.py tests/browser_phase4_admin.py tests/browser_output_safety.py tests/browser_api_security.py`: **25 passed, 17 warnings in 389.96s**, log `venv/integration-browser-1co6ktu9/pytest.log`. Coverage includes short query rejection, timeout, preservation of input, 500 response masking and support reference, manual retry, administrator recovery errors, enrollment, auth, profile updates, request lifecycle, administrator forms, literal stored text and browser API permissions. This run used the build before the final donor-search and shared-deadline refinements. The affected flows were selected for final build verification.
- Final `npm.cmd test`: **55 passed, 0 failed or skipped**. Final `npm.cmd run lint`: **exit 0**. Final `npm.cmd run build`: **exit 0**, 120 modules, CSS 16.29 kB (gzip 4.39 kB) and JS 560.96 kB (gzip 140.17 kB). The existing 500 kB bundle warning remains.
- `venv/Scripts/python.exe -m ruff check --select E9,F63,F7,F82 tests/test_domain_validation.py tests/browser_phase4_forms.py tests/browser_phase4_auth.py tests/browser_phase4_account.py tests/browser_enrollment.py tests/browser_erasure.py`: **All checks passed!** `git diff --check`: **exit 0**, with existing LF-to-CRLF notices.
- Final build browser verification `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_forms.py tests/browser_enrollment.py tests/browser_erasure.py tests/browser_donor_reset.py`: **7 passed, 17 warnings in 114.14s**, log `venv/integration-browser-gj1xzbuj/pytest.log`. Confirmed stalled query abort with manual recovery, safe error reference display, administrator recovery step on error, visitor guidance and authorized donor search, enrollment with a formatted number and leading-zero postal code, erasure failure/reload and guarded approval, and both password reset journeys. Two cases were new to this build, for **27 distinct passing browser cases** across the two runs.

Remaining issues and limits:

- Tests ran on Python 3.14.5 with isolated SQLite plus Chromium and synthetic providers. The workstation lists PostgreSQL 18 and Python 3.14. Production Python 3.11/PostgreSQL 16, deployed origins/cookies and live mail/CAPTCHA behavior remain unverified. The opt-in concurrency test was skipped in this task's SQLite run and exercised in Task 4. Full integrated verification remains scheduled for Task 9.
- An aborted HTTP write can still commit on the server. The UI preserves recoverable inputs and offers guidance to verify state before retrying. Existing server idempotency and delivery limitations remain in the cumulative backlog. Final review found no known new functional failure or security regression in tested paths.

Final Git gate: `development`. HEAD and `origin/development` remain `f3763320cb2e22369de41e8ce7f479577f6a8a4c`, matching the verified GitHub branch SHA, with divergence `0 0` and an empty index. Changes from Tasks 1–5 remain local and uncommitted. Branches created, commits, pushes and history changes during Task 5: **0**. Existing work and `.claude/` were preserved. **Task 6 awaits explicit approval.**

## Task 6 — Responsive design, accessibility and navigation

Status: PARTIAL. The local layout, navigation and keyboard checks passed. Assistive-technology and cross-browser verification remain open.

The branch gate passed. `development`, `origin/development` and the read-only GitHub development check matched `f3763320cb2e22369de41e8ce7f479577f6a8a4c` with divergence `0 0`. The Phase 1–3 commits remain ancestors. Existing Phase 4 changes and `.claude/` were preserved.

The Chromium baseline visited 45 public, donor and administrator routes at 320px, 375px, 768px, 1024px and 1440px. The inventory includes direct detail URLs, both OTP/password flows entered through their forms, and an unknown URL for the 404 page. It recorded findings in 78 of 225 route-and-width checks. Many were repeated manifestations of the same hidden sidebar, clipping and link defects. Source review also found mouse-only table sorting and carousels, nested controls, generic titles and redundant or missing landmarks. Chrome DevTools MCP and its Lighthouse tool were unavailable. The browser checks use the installed Chromium build with Playwright and DevTools accessibility snapshots.

Plan: make navigation and tables accessible through shared components, repair broken destinations and compact layouts, keep the existing branding, then rerun the full route matrix and targeted keyboard and workflow tests.

Changes implemented:

- Shared public navigation uses real links, an accessible menu button, current-page indication and Escape focus return. Admin navigation collapses out of the focus order when closed on narrow screens. It exposes labeled, keyboard-reachable actions and keeps the existing server sign-out and recovery flow.
- Each route has one focusable main landmark. The public and administrator shells offer a skip link. Route changes set a descriptive document title and move focus to the new content. The app uses its existing logo as the tab icon.
- Wide tables use labeled scroll regions that accept keyboard focus. Column headers retain their table semantics. Sort controls are native buttons with `aria-sort`. Request detail triggers report expansion state, and the detail panel stays available inside the narrow table viewport. Pagination wraps and announces the current page.
- Corrected the hospital form's return link and the available-donor page's request link. Replaced nested links and buttons with single controls. The About carousels expose named buttons and announce the active photo. Empty fixed-width animation placeholders caused 320px horizontal overflow and were removed.
- Fixed desktop/tablet login overlap, narrow OTP sizing, visible focus, reduced-motion support and selected low-contrast or undersized controls within the existing red and blue palette. The page-level overflow mask was removed so the checks detect clipping instead of concealing it.
- Browser transport now decodes URL-escaped asset paths, while keeping the existing path containment check. The intermediate fixture first reported four existing images with spaces in their filenames as broken. They loaded after the fixture fix. The About header's missing image was a real path error, replaced with the shared LifeConnect asset.

Task 6 file inventory:

- `frontend/index.html`, `frontend/src/App.jsx`, and the new `frontend/src/responsive.css`.
- Added `frontend/src/components/PublicHeader.jsx`, `TableScroll.jsx` and `frontend/src/hooks/useNavigationDisclosure.js`. Updated `AdminPagination.jsx`, `RequestPagination.jsx`, `RequestsTable.jsx` and `RequestDetails.jsx`.
- Public, help and error pages: `Landing.jsx`, `AboutUs.jsx`, `BloodBanks.jsx`, `FetchDonors.jsx`, `AvailableDonors.jsx`, `AdminHelp.jsx`, `NotFound.jsx`.
- Auth and donor pages: `AdminLogin.jsx`, `AdminSignup.jsx`, `AdminForgetPassword.jsx`, `AdminOTPVerificationPage.jsx`, `AdminNewPassword.jsx`, `DonorLogin.jsx`, `DonorForgetPassword.jsx`, `DonorOTPValidationPage.jsx`, `DonorNewPassword.jsx`, `DonorDashboard.jsx`, `DonorDetailsUpdateConfirmation.jsx`, `RegisterDonor.jsx`, `NewDonorRegistrationConfirmation.jsx`, `GenerateRequests.jsx`, `BloodRequestConfirmation.jsx`, `QueryPageDonor.jsx`, `PrivacyErasure.jsx`.
- Administrator pages: `AdminBase.jsx`, `AdminDashboard.jsx`, `AdminAccounts.jsx`, `ManageCertificates.jsx`, `GenerateCertificate.jsx`, `ManageDonorsAdmin.jsx`, `ManageHospitalDetails.jsx`, `AddNewHospital.jsx`, `QueryPageAdmin.jsx`, `NewRequestsAdmin.jsx`, `OngoingRequestsAdmin.jsx`, `ClosedRequestsAdmin.jsx`, `ExpiredRequestsAdmin.jsx`, `DeclinedRequestsAdmin.jsx`, `RequestApprovalConfirmation.jsx`, `OngoingRequestsUpdationConfirmation.jsx`, `ExpiredRequestsUpdationConfirmation.jsx`.
- Added `tests/browser_phase4_layout.py`. Updated `tests/browser_donor_reset.py` for encoded static asset paths and `tests/browser_phase4_auth.py` to exercise the real logout button. Updated this progress file.
- Backend routes, schemas, auth dependencies, request transactions, CSS dependencies and database migrations were unchanged by Task 6.

Verification:

- Baseline `LC_LAYOUT_BASELINE=1` with `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_layout.py -s --tb=short --show-capture=no`: **3 audit groups completed**, 17 warnings in 156.49s, log `venv/integration-browser-lx6moflk/pytest.log`. Baseline recorded 25 public and 53 administrator route-and-width entries with findings. This diagnostic mode reports issues instead of failing assertions.
- First diagnostic rerun, same command: **3 groups completed**, 17 warnings in 157.96s, log `venv/integration-browser-7xe8z9ja/pytest.log`. Administrator and donor groups had zero findings. The only remaining public finding was document overflow on About at 320px. A visual probe traced it to two 300px empty animation blocks inside padded content.
- First enforcing run `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_layout.py -s --tb=short --show-capture=no`: **4 passed, 1 failed, 17 warnings in 190.49s**, log `venv/integration-browser-2mttr7bd/pytest.log`. Both keyboard tests and the protected route groups passed. The public group reported two donor login overflow samples during rapid resizing. Separate settled loads of Donor Login at all five widths reported no overflow. The matrix now waits for the requested viewport and two rendering frames, resetting scroll before taking measurements.
- Visual checks on About at 320px, Administrator Login at 1024px and Landing at 1440px showed no page overflow after the fixed-width About blocks were removed. The tablet login screenshot also caught a return-link color regression from replacing a nested button/anchor. Both login pages now set the anchor's color directly. The keyboard regression includes measured contrast for those links and the current administrator navigation item.
- `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_authorization_matrix.py tests/test_api_contract.py --tb=short --show-capture=no`: **55 passed, 17 warnings in 46.94s**. Isolated SQLite and synthetic accounts. The server continues to enforce authorization and the API contracts.
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_auth.py tests/browser_phase4_requests.py tests/browser_phase4_admin.py tests/browser_phase4_forms.py tests/browser_output_safety.py`: **20 passed, 17 warnings in 304.80s**, log `venv/integration-browser-rn4_fpzd/pytest.log`. Run on the build before the final return-link color and touch-target CSS refinements. Covers session and logout handling, requests, administrator actions, form recovery and safe DOM output.
- Final `npm.cmd test`: **55 passed, 0 failed or skipped**. Final `npm.cmd run lint`: **exit 0**. Final `npm.cmd run build`: **exit 0**, 124 modules, CSS 22.07 kB (gzip 5.83 kB) and JS 557.46 kB (gzip 140.20 kB). The existing 500 kB bundle warning remains.
- `venv/Scripts/python.exe -m ruff check --select E9,F63,F7,F82 tests/browser_phase4_layout.py tests/browser_donor_reset.py tests/browser_phase4_auth.py`: **All checks passed!** `git diff --check`: **exit 0**, with existing LF-to-CRLF notices.
- Final-build `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_donor_reset.py tests/browser_enrollment.py tests/browser_erasure.py tests/browser_phase4_account.py`: **6 passed, 17 warnings in 109.38s**, log `venv/integration-browser-dcw3unba/pytest.log`.
- Final-build `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_layout.py -s --tb=short --show-capture=no`: **5 passed, 17 warnings in 199.95s**, log `venv/integration-browser-y9rz7jsz/pytest.log`. All 225 samples across 45 routes and five widths had zero layout findings. No small-control observations below the audit's 24px cutoff at 320px or uncaught page errors were recorded. The separate keyboard tests passed 44px menu sizing, skip navigation, focus indication and restoration, current page, carousel interaction, native table sorting, horizontal scrolling, expanded request details, a single protected main landmark and named controls in the Chromium accessibility tree. The selected login and navigation contrast samples passed 4.5:1. Together with the earlier workflow run and the final-build account run, 31 distinct browser cases passed across disjoint modules.

Security and verification limits:

- Protected routes still use the existing role guards. The sidebar's visibility and current-page state only affect presentation. The existing logout call, session revocation and failure feedback remain in place. The repaired links lead to the canonical guarded pages. Third-party profile links, fonts and images were not fetched in the synthetic browser run.
- Testing used local Chromium, DevTools accessibility trees, computed contrast for selected controls, synthetic role sessions and Python 3.14.5 with isolated SQLite. There is no Lighthouse, manual assistive-technology or Safari/Firefox result for this task. The full integrated suite and production-compatible checks remain pending. `Available Donors` remains the pre-existing legacy route without a public donor data source. The blood-request and authorized management routes remain the supported entry points.

Final Git: `development`, HEAD and `origin/development` at `f3763320cb2e22369de41e8ce7f479577f6a8a4c`, matching the live GitHub read at the gate. Divergence `0 0`. The working tree has 77 modified tracked entries and 32 untracked entries, including existing work. The index is empty. Branches created, commits, pushes and history changes during Task 6: **0**. Changes remain local and uncommitted. **Task 7 awaits explicit approval.**

## Task 7 — Loading states and user experience

Status: PARTIAL. Local feedback and workflow checks passed. Production-equivalent and live-provider verification remain open.

Git gate passed on `development`. HEAD, `origin/development` and the live read-only GitHub check matched `f3763320cb2e22369de41e8ce7f479577f6a8a4c`, divergence `0 0`. Phase 1–3 commits remain ancestors. All earlier work and `.claude/` were preserved.

Initial findings and plan:

- Changing record IDs could leave the previous record editable until the next response arrived. Read loaders ignored some stale results but left obsolete calls running. Repeating a resolved search sent a redundant request. Plan: make read state specific to the active loader and revision, abort superseded reads, preserve manual retry and avoid resetting the same filter.
- Dismissing autocomplete could turn results into a false empty state or let a delayed response reopen the dropdown. Plan: distinguish dismissal, debounce, pending, results, failure and true emptiness.
- Donor query history depended on an undocumented response field. Legacy receipt routes announced success or notification delivery on a direct visit. Hospital creation success disappeared during the navigation itself. Plan: use the existing owner-only history API, carry only a non-sensitive confirmation marker through navigation and show neutral guidance without a verified receipt.
- Request updates could change pages or close the detail panel while a write was pending. Several asynchronous controls gave limited pending or retry feedback. Failed administrator sign-out could reload the app and start restoring the still-valid cookie. Plan: give busy states visible labels, protect pending controls, use safe explicit read retries or logout retries, and avoid recovery steps that automatically resend writes.

Changes implemented:

- Shared data hooks now bind data and errors to the active loader/revision, show pending state immediately on record changes, pass abort signals to reads, and exclude obsolete state writes. An already abandoned HTTP response cannot initiate session refresh. Certificate, query, dashboard, request and record loaders use the same cancellation path. Current pagination actions preserve the relevant page and step back after removing its last record. Matching resolved searches reuse displayed results and matching failed searches can retry.
- Added static, assistive-technology-hidden skeletons where the expected table or metric-card structure helps. Loading messages remain accessible text. Blood banks gained a read retry. Donor search waits before rendering counts or empty results, and the legacy available-donor screen explains its actual empty state without accessing a public directory.
- The blood bank UI previously counted records but rendered blank names and addresses because it read legacy column names. It now uses the real hospital name, address, city and pincode from the existing API. Filtering remains local and its totals disclose when only the loaded portion of the directory is searchable.
- Hospital autocomplete aborts on supersession or dismissal, separates completed empty results from closed results, reuses a completed identical lookup on refocus, and retains explicit retry and keyboard dismissal. The selected hospital and form contents remain stable until the user changes the selection.
- Pending request updates and closures disable conflicting disclosure/pagination controls. Successful replies use the exact canonical row from the successful response, avoiding a whole-list reload. Hospital creation shows its success on the destination page. Certificate management announces pending work while preserving the existing download/removal contract.
- Donor history uses `GET /api/v1/queries/my-queries`, scoped by the existing server owner check, and updates after a confirmed creation. The initial read, retry and empty/error state are independent of the submission form. No extra profile data is stored or passed through the URL.
- Registration success now follows an actual successful creation. Direct visits show neutral guidance. Four unused confirmation URLs no longer display sample details or claim approval, closure, profile updates or email delivery. The existing routes and server authorization remain available.
- Administrator and donor sign-out controls have pending and duplicate protection. Administrators stay in the current app after an unconfirmed sign-out and can explicitly retry the existing revocation endpoint. A failed server sign-out can leave its refresh cookie usable after a full browser reload until revocation succeeds. The UI continues to describe it as unconfirmed.

Files added or modified:

- `frontend/src/App.jsx`, `responsive.css`, `hooks/useApiData.js`, `hooks/usePagedData.js` and `hooks/useRequestList.js`.
- `frontend/src/components/AdminPagination.jsx`, `AdminRecordForm.jsx`, `AsyncState.jsx`, `CloseRequestForm.jsx`, `RequestDetails.jsx`, `RequestsTable.jsx` and new `ConfirmationFallback.jsx`.
- `frontend/src/pages/AddNewHospital.jsx`, `AdminAccounts.jsx`, `AdminBase.jsx`, `AdminDashboard.jsx`, `AdminLogin.jsx`, `AdminProfile.jsx`, `AnalyticsAdmin.jsx`, `AvailableDonors.jsx`, `BloodBanks.jsx`, `DonorDashboard.jsx`, `DonorDetailsUpdateConfirmation.jsx`, `DonorLogin.jsx`, `ExpiredRequestsAdmin.jsx`, `ExpiredRequestsUpdationConfirmation.jsx`, `FetchDonors.jsx`, `GenerateRequests.jsx`, `ManageCertificates.jsx`, `ManageDonorsAdmin.jsx`, `ManageEachDonorAdmin.jsx`, `ManageEachHospitalAdmin.jsx`, `ManageHospitalDetails.jsx`, `NewDonorRegistrationConfirmation.jsx`, `NewRequestsAdmin.jsx`, `OngoingRequestsAdmin.jsx`, `OngoingRequestsUpdationConfirmation.jsx`, `PrivacyErasure.jsx`, `QueryPageAdmin.jsx`, `QueryPageDonor.jsx`, `RegisterDonor.jsx` and `RequestApprovalConfirmation.jsx`.
- `frontend/src/services/api/admin.js`, `bloodRequests.js`, `certificates.js`, `donors.js`, `hospitals.js`, `privacy.js`, `queries.js`, plus `frontend/src/services/http.js` and `http.test.js`.
- New `tests/browser_phase4_feedback.py`. Updated `tests/browser_phase4_auth.py`, `browser_phase4_forms.py`, `browser_phase4_requests.py`, `browser_enrollment.py` and this progress file.

Verification:

- Baseline `npm.cmd test`: **55 passed**. `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_query_ownership.py tests/test_api_contract.py tests/test_authorization_matrix.py tests/test_session_revocation.py tests/test_error_responses.py --tb=short --show-capture=no`: **73 passed, 17 warnings in 74.89s**. The Task 7 product changes are frontend only.
- Baseline `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_feedback.py -k 'record_change or direct_confirmation or identical_search' --tb=short --show-capture=no` on the Task 6 build: **3 failed, 2 deselected, 17 warnings in 52.06s**, log `venv/integration-browser-1qqhi531/pytest.log`. It reproduced the visible old hospital, direct registration success and redundant identical search. These are expected red regressions.
- Current frontend `npm.cmd test`: **56 passed, 0 failed or skipped**. Lint and production build passed. First Task 7 build: 125 modules, CSS 22.43 kB (gzip 5.92 kB), JS 553.60 kB (gzip 140.52 kB). Existing chunk warning remains. Targeted Ruff and `git diff --check` passed at this checkpoint.
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_feedback.py tests/browser_phase4_auth.py tests/browser_phase4_forms.py --tb=short --show-capture=no`: **11 passed, 1 failed, 17 warnings in 193.01s**, log `venv/integration-browser-ycu5fqo2/pytest.log`. All five new feedback tests and four auth cases passed. The older query test matched both the form success status and the new history loading status. Its corrected assertion targets the form and also checks the persisted history row. Final results follow.
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_requests.py tests/browser_phase4_admin.py tests/browser_enrollment.py tests/browser_phase4_account.py tests/browser_erasure.py --tb=short --show-capture=no`: **16 passed, 17 warnings in 271.15s**, log `venv/integration-browser-jkuatpq1/pytest.log`. Includes disabling request pagination while a write is pending, legitimate enrollment confirmation and preserved administrator, profile, request and erasure workflows.
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_layout.py -s --tb=short --show-capture=no`: **5 passed, 17 warnings in 214.16s**, log `venv/integration-browser-1jezd2ab/pytest.log`. The 225 samples reported no layout failures or uncaught browser errors. One below-24px observation on the new registration fallback was found. The link now uses the existing 44px footer-link treatment, with a regression assertion for that size. Final focused checks cover this and the populated bank list.
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_feedback.py tests/browser_phase4_forms.py tests/browser_phase4_layout.py -k 'blood_bank_loading or direct_confirmation or donor_query_history or test_query_validation_timeout or public' -s --tb=short --show-capture=no`: **7 passed, 7 deselected, 17 warnings in 162.22s**, log `venv/integration-browser-79ax0_om/pytest.log`. Covers canonical populated blood bank records, loading, retry and filtering, donor history isolation and refresh, query timeout and one explicit successful retry, direct confirmation guidance, public search and the public layout and keyboard checks. The final receipt-link size check was added after this run started.
- Final-build `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_feedback.py -k direct_confirmation --tb=short --show-capture=no`: **1 passed, 5 deselected, 17 warnings in 27.42s**, log `venv/integration-browser-i1mgtjeg/pytest.log`. The mobile registration link measured at least 44px. Registration, donor profile and all three administrator confirmation direct visits showed the correct neutral guidance. This repeated case is included in the **34 distinct passing browser cases** across the Task 7 runs.
- Final frontend tests **56 passed**. Final lint and production build exited **0**. Final bundle had 124 modules, CSS 22.43 kB (gzip 5.92 kB) and JS 553.53 kB (gzip 140.48 kB). The existing bundle warning remains. `venv/Scripts/python.exe -m ruff check --select E9,F63,F7,F82 tests/browser_phase4_feedback.py tests/browser_phase4_auth.py tests/browser_phase4_forms.py tests/browser_phase4_requests.py tests/browser_enrollment.py` and `git diff --check` passed.

Security review and limits:

- The API still determines identity, role and ownership. The donor history call uses the existing authenticated `my-queries` endpoint. Its browser test seeded different donors' queries with the same submitted email and verified only the signed-in owner's query appears. It also confirmed one write for a double submission. Backend authorization, OTP and rate-limit controls, cookie policies, certificate access and database transactions retain their earlier behavior.
- Canceled reads never resend or start a session refresh once abandoned. The existing single authenticated replay after a definitive 401 is retained. Ambiguous write outcomes still require explicit user action and verification. No server idempotency guarantee or completed email delivery is inferred. No new critical vulnerability was found.
- The query history shows up to the server's default 100 recent results. Blood bank filtering uses the loaded page of up to 200 records and identifies the loaded subset when it differs from the directory total. Existing application/provider and deployment limitations remain in the backlog.
- Local verification uses Chromium, Python 3.14.5, isolated SQLite and synthetic account/provider responses. Production Python 3.11/PostgreSQL 16, deployed browser/network configuration and live provider behavior remain unverified. The final integrated suite remains scheduled for Task 9.

Final Git: `development`, HEAD and `origin/development` at `f3763320cb2e22369de41e8ce7f479577f6a8a4c`, matching the live GitHub gate. Divergence `0 0`. The index is empty. The working tree has 81 modified tracked entries and 34 untracked entries including earlier work. Branches created, commits, pushes and history changes during Task 7: **0**. All changes are local and uncommitted. **Task 8 awaits explicit approval.**

## Task 8 — Certificate generation and download workflows

Status: PARTIAL. The supported local certificate lifecycle passed. Production storage and live SMTP and inbox verification remain open.

Branch gate: `development`, HEAD, tracking ref and live GitHub all matched `f3763320cb2e22369de41e8ce7f479577f6a8a4c`. Divergence `0 0`. All three earlier phase commits are ancestors. The restricted network read failed and the approved read-only retry passed.

Findings and plan: fixed rendering coordinates could clip long names and locations. Retained files could be downloaded but lacked in-app preview and a UI for the existing owner-verified email route. A successful non-file response could be downloaded as a certificate. The plan was to fit or wrap fields, preview and download via the authenticated read, add a confirmed email action, and verify behavior with synthetic mail and disposable private storage.

- The renderer preserves the shipped template for fields that fit. Longer fields use the plain layout, wrap by rendered width and increase the canvas height to keep every line. The blank template, legacy text fallback, validated file reads, publication, file names and size limits remain in place.
- Generation and management can preview PNGs and small legacy text files via the same private download endpoint. The client rejects empty files or media types that do not match the requested format. Preview HTML is never inserted into the DOM. The existing CSP permits the PNG preview's data URL. The browser harness now forwards the real MIME type of API responses.
- The administrator list offers a confirmed email action for a retained certificate. It supplies the existing filename and donor ID. The server still checks the committed certificate owner and resolves the registered address. Queueing feedback makes no claim of relay acceptance or inbox delivery. The UI explains the possible loss of download access after relay acceptance and offers an explicit read refresh. The missing-file response no longer echoes the supplied name.
- In-flight guards prevent repeated submits within the same screen. The API intentionally still permits separate generation requests and has no cross-tab idempotency contract. Existing acceptance records prevent resubmission of a retained, already accepted file under normal cleanup failure. Manual generation and the close workflow use the same protected storage and rendering. No donor-facing download API was added. Donors use the existing registered-email workflow.

Files: `app/api/v1/certificates.py`, `app/services/certificate_service.py`, `frontend/src/pages/GenerateCertificate.jsx`, `frontend/src/pages/ManageCertificates.jsx`, new `frontend/src/components/CertificatePreview.jsx`, `frontend/src/responsive.css`, `frontend/src/services/api/certificates.js`, `frontend/src/services/api/api.test.js`, `tests/test_certificate_lifecycle.py`, `tests/browser_phase4_admin.py`, `tests/browser_donor_reset.py`, `docs/setup.md`, and this report. No schema, dependency, migration or deployment configuration changes.

Verification:

- Baseline `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_certificates.py tests/test_certificate_hardening.py tests/test_certificate_lifecycle.py tests/test_authorization_matrix.py tests/test_api_contract.py --tb=short --show-capture=no`: **92 passed, 2 skipped, 18 warnings in 21.79s**.
- Expanded `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_certificates.py tests/test_certificate_hardening.py tests/test_certificate_lifecycle.py tests/test_authorization_matrix.py tests/test_api_contract.py tests/test_request_transitions.py tests/test_commit_before_response.py tests/test_erasure.py --tb=short --show-capture=no`: **113 passed, 2 skipped, 18 warnings in 114.96s**. Covers validated donor identity, request defaults, rendering bounds, invalid files, ownership and authorization, acceptance deduplication, private publication, committed removal and close/erasure behavior. Both skips are Windows-specific filename/symlink cases.
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_admin.py tests/browser_phase4_requests.py -k 'certificate or close' --tb=short --show-capture=no`: **3 passed, 9 deselected, 17 warnings in 62.18s**, log `venv/integration-browser-zdhj0ddu/pytest.log`. Includes MIME rejection, preview retry and rendered PNG, byte-for-byte download, duplicate clicks, wrong-owner denial, queue acknowledgement with relay failure retaining the file, confirmed durable removal, and earlier request-close flows.
- `npm.cmd test`: **57 passed**. `npm.cmd run lint` and `npm.cmd run build`: passed. Build transformed 125 modules. JS 556.94 kB (gzip 141.57), CSS 22.60 kB (gzip 5.97). Existing bundle-size warning remains.
- `venv/Scripts/python.exe venv/integration_linux_20261128.py`: **20 passed, 0 skipped, 1 warning in 85.13s**, offline Linux 6.18.60 with Python 3.11.18, log `venv/integration-linux-w2y7f74t/guest-log.txt`. Runs `python -m pytest -q -rs -p no:cacheprovider --noconftest tests/test_certificate_hardening.py` inside the disposable guest. Both Windows-skipped filesystem cases passed there. This run is limited to hardening and does not certify the integrated application on Python 3.11/PostgreSQL 16.
- `venv/Scripts/python.exe -m ruff check --select E9,F63,F7,F82 app/api/v1/certificates.py app/services/certificate_service.py tests/test_certificate_lifecycle.py tests/browser_phase4_admin.py tests/browser_donor_reset.py` and `git diff --check`: passed.

Security and limits: The owner check, administrator-only access, private storage, atomic file publication and durable removal remain intact. No new critical vulnerability was found. Synthetic responses exercised relay failure and acceptance, but live SMTP, delivery to an inbox, production volume behavior and the full PostgreSQL 16 integration remain unverified. The existing email task is not a delivery receipt. The renderer still depends on the deployment font for script and glyph coverage. The remaining production and integration checks are scheduled for Task 9.

Final Git: `development` at `f3763320cb2e22369de41e8ce7f479577f6a8a4c`, matching the tracking ref and live GitHub gate with divergence `0 0`. The index is empty. The working tree has 84 tracked modifications and 35 untracked entries including earlier work. Branches created, commits, pushes and history changes during Task 8: **0**. All work remains local and uncommitted. **Task 9 awaits explicit approval.**

## Task 9 — Frontend and backend integration verification

Status: PARTIAL. Approved after Task 8. `development`, its tracking ref and live GitHub all resolve to `f3763320cb2e22369de41e8ce7f479577f6a8a4c`. Divergence is `0 0`. Phase 1 `cf74a9c`, Phase 2 `efe4d16` and Phase 3 `0d0189d` are ancestors. The index is empty.

- Initial review covered the API domain modules, OpenAPI snapshot, access-token refresh and logout, Vite base URL, Docker Compose, Nginx proxy, FastAPI CORS and the existing test harnesses. The regular production build embedded `http://localhost:8000` from the local frontend environment. The old production fallback also used localhost when the variable was absent. Compose already explicitly uses same-origin requests.
- Plan: default standalone production builds to the same-origin API, document build-time override behavior, compare each API wrapper with the backend snapshot, and exercise a React API request through local HTTPS. Run the full backend suite with disposable PostgreSQL and Redis, frontend checks, all opt-in browser modules, and the responsive and keyboard suite.

### Implementation and review

- `frontend/src/services/api/client.js` defaults an unset production API URL to same-origin. The development fallback and explicit configuration remain supported. `frontend/.env.example` and `docs/setup.md` show the same-origin proxy setting and how to scope direct API overrides to development.
- `frontend/src/services/api/api.test.js` checks all 57 exported API wrappers and both cookie session operations against the backend snapshot. Backend contract tests verify the same snapshot against live FastAPI route definitions. Existing focused tests and browsers check response schemas, UI consumption, and authorization. The original assertions remain intact.
- `tests/browser_https_session.py` now captures the actual React blood bank API response through the local Nginx reverse proxy and checks for bundle console errors or uncaught page errors. Existing secure-cookie, origin, rotation, logout and certificate checks remain.
- The tracked files above and `PHASE_4_TASK_PROGRESS.md` and `PHASE_4_COMPLETION_REPORT.md` contain Task 9 work. No backend contract, auth setting, dependency, lockfile or deployment file changed in Task 9. The workstation’s existing `frontend/.env` override remains in place and was superseded only in the test build process.

### Test results

- `venv/Scripts/python.exe venv/integration_verify_20261128.py` ran the complete backend suite with fresh disposable PostgreSQL 18 and Redis. **741 passed, 2 skipped, 120 warnings in 1113.20s (0:18:33)**, exit 0. Log `venv/integration-final-24zcpvr0/pytest.log`. Skips were the Windows filename character and symlink privilege cases at `tests/test_certificate_hardening.py:134` and `:168`. Both previously passed on this backend code under Linux Python 3.11.18. The full integrated suite ran on Python 3.14.5. Services stopped after the run.
- `venv/Scripts/python.exe venv/integration_focus_20261128.py tests/test_api_contract.py tests/test_authorization_matrix.py tests/test_session_origin.py tests/test_session_revocation.py tests/test_refresh_sessions.py --tb=short --show-capture=no`: **74 passed, 17 warnings in 102.56s**.
- `npm.cmd test`: **58 passed, 0 failed or skipped**. `npm.cmd run lint` and `npm.cmd ls --depth=0` exited 0. `npm.cmd run build` passed with the workstation override. The final `node --input-type=module -e "process.env.VITE_API_URL = ''; const { build } = await import('vite'); await build()"` run produced the same-origin production frontend, 125 modules and 556.92 kB JS. A separate build with environment files disabled and no `VITE_API_URL` passed, with no localhost API URL in its JS. The existing bundle-size warning remains.
- With `venv/Scripts/python.exe venv/integration_browser_20261128.py` and `--tb=short --show-capture=no`, core browser modules (`browser_api_security`, `browser_donor_reset`, `browser_enrollment`, `browser_output_safety`, `browser_erasure`) had **6 passed in 128.82s**. Donor and feedback/form modules (`browser_phase4_auth`, `browser_phase4_account`, `browser_phase4_feedback`, `browser_phase4_forms`) had **15 passed in 278.87s**. Administrator and request modules (`browser_phase4_admin`, `browser_phase4_requests`) had **12 passed in 238.07s**.
- `venv/Scripts/python.exe venv/integration_browser_20261128.py tests/browser_phase4_layout.py -s --tb=short --show-capture=no`: **5 passed in 233.56s**. The five widths yielded **225 samples across 45 routes** with no layout findings, sub-24px observations at 320px, or uncaught page errors. Keyboard and accessibility assertions passed.
- `venv/Scripts/python.exe venv/integration_https_20261128.py`: with the strengthened React proxy assertion, the original build resulted in **1 failed, 2 passed in 69.87s**. The React request never reached the test proxy. Same-origin build **3 passed in 75.45s**. Final rerun with page-error and application-bundle console checks **3 passed in 50.96s**, with no such errors. Both reset tests also appear in the core group. Across the final groups **39 distinct browser cases passed**. Each browser invocation above recorded 17 warnings. Exact module paths and log locations are in [the completion report](PHASE_4_COMPLETION_REPORT.md#verification-commands-and-observed-results).
- Fatal Ruff check passed for all changed Python files. `venv/Scripts/python.exe -m pip check` returned `No broken requirements found.` `venv/Scripts/python.exe -m alembic heads` returned `0015 (head)`. `git diff --check` exited 0. The 35 new Phase 4 files have no trailing whitespace.

Security and limits: The change routes the standalone production client through the same-origin proxy while preserving explicit API URLs. Backend origin rules, CORS, rotation and revocation, role checks and private certificate authorization still pass local regression tests. No newly discovered critical vulnerability was found. The production Python 3.11/PostgreSQL 16 combination was unavailable. The full local suite uses standard SQLite fixtures and opt-in PostgreSQL 18 and Redis cases. The Docker server was unavailable. Live providers, deployment and wider browser/accessibility verification remain recorded in the completion report.

Final Git: `development` at `f3763320cb2e22369de41e8ce7f479577f6a8a4c`, matching `origin/development`. Index empty. Working tree has 87 tracked modifications and 36 untracked files, of which one predates Phase 4. Branches created, commits and pushes during Phase 4: **0**.

Final Task 9 and Phase 4 verdict: **PARTIAL**. All executed final local checks passed. Production verification limits and existing workflow gaps keep full acceptance open. The [completion report](PHASE_4_COMPLETION_REPORT.md) records the final evidence and complete file inventory.
