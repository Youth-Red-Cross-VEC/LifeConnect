# Historical exposure and coordinated history cleanup

Historical Git objects include a database dump containing personal information, identity numbers and password hashes, and older SQL seed revisions contained account details. Removing a file from the current tree does not remove historical objects, forks, pull request refs, caches or copies. Do not reproduce real values in tickets, documentation, commands, logs or screenshots. Restrict access to incident evidence and involve the college data owner and security lead promptly. Assess notification obligations with qualified counsel; do not assume compliance.

**Release status.** The incident remains open and blocks production release. Automated secret-pattern scans provide separate evidence about the scanners' rules. Closure requires the authorized incident owners to verify containment, determine notification and credential actions, and account for historical refs and external copies. [Remediation backlog](../FINAL_REMEDIATION_BACKLOG.md)

## Containment and credential response (owner authorization required)

The repository administrator must first make the repository private using step 1 of the owner-executed command runbook below. Then perform this inventory and response.

1. Inventory affected environments, accounts, providers, users, data categories and exposure dates using restricted evidence. Treat all exposed hashes as compromised; reset affected passwords through a verified channel. Do not email passwords or hashes.
2. Inventory every credential potentially present in accessible history, logs and dumps, including JWT signing keys, database credentials, SMTP credentials and service API keys. Determine actual exposure before rotating; also restrict and rotate any affected provider keys. Coordinate replacement and rollback with service owners, provision replacements in the secret manager, update all services and revoke old credentials after cutover. Verify application health without printing secret values.
3. With explicit authorization, revoke refresh sessions in every affected environment and invalidate access tokens. Rotating `SECRET_KEY` across all instances invalidates tokens signed with the old key; coordinate deployment to avoid mixed keys. Verify both old access and refresh tokens fail, and that a newly authenticated user works. Revoking refresh rows alone does not guarantee immediate access-token invalidation. Record time, owner, evidence and completion in the restricted incident record.
4. Ask the authorized data owner to decide user notification, preservation of evidence, backup handling and any reporting. Secure the local dump and backups; do not delete evidence without an approved retention decision.

## Prepare a rewrite (do not execute without explicit authorization)

1. Freeze writes and coordinate a maintenance window with all contributors. Inventory **all** remote branches, tags, protected refs, pull requests, forks, releases, Git LFS objects, CI artifacts, caches and external clones. Capture ref names and object IDs before work; protect the backup as sensitive data with restricted access and an owner-approved expiry.
2. In an isolated environment make and validate a restricted mirror backup and a separate fresh mirror clone. Install and verify `git-filter-repo` using the official instructions. Inspect every affected path and revision, including renamed files, SQL seeds and documentation. Build a confidential removal inventory outside the repository; avoid passing sensitive literals on command lines or committing replacement lists.
3. In the disposable mirror, perform a **single** planned `git filter-repo` invocation that removes all confirmed dump paths (including renames) and applies a carefully reviewed replacement file where required. Use literal placeholders such as `literal:EXAMPLE_VALUE==>REDACTED` only to illustrate the format. Do not assume filename removal alone catches copied data. Follow the tool documentation for replacement syntax and binary data limitations.
4. Verify all rewritten refs, tags and object contents using independent secret scanners and targeted PII/dump searches, including renamed paths and binary artifacts. Check commit counts, branch tips, signatures, application builds and restore procedures. A clean scanner result is not proof that personal information is absent. Have a second authorized reviewer approve the exact ref mapping and push plan.
5. Only after explicit approval, coordinate branch protection changes and force-update the approved branches and tags. Do not push mirror internals or pull request refs blindly. Request GitHub Support purge cached objects and inaccessible refs; address releases, Actions artifacts, LFS, forks and third-party copies separately. GitHub and fork owners control those copies.
6. Instruct contributors to replace old clones and migrate work by reviewed patches, never merge old history back. Re-scan the remote and monitor for reintroduction. Restore branch protections and document remaining copies and owner actions.

Reference: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository


## Owner-executed command runbook

This is PREPARE ONLY. These commands have not been executed by the remediation agent. The repository administrator must record a maintenance window and obtain incident-owner authorization before the rewrite.

1. Repository administrator makes the repository private first. Verify access with a signed-out browser and the repository settings.

   ```bash
   gh repo edit Youth-Red-Cross-VEC/LifeConnect --visibility private --accept-visibility-change-consequences
   gh repo view Youth-Red-Cross-VEC/LifeConnect --json visibility --jq .visibility
   ```

2. College data owner and incident lead scope exposed paths, data subjects, hashes, credentials, dates, forks, artifacts and caches in a restricted incident register. College identity owner forces affected password resets and revokes sessions and signing credentials using the coordinated containment procedure above. College data owner determines and delivers subject notifications. Keep personal values out of commands and repository artifacts.

3. Repository administrator freezes writes and creates a fresh mirror on restricted incident storage. Set INCIDENT_ROOT to an approved empty private directory. Keep its backup under the incident retention policy.

   ```bash
   umask 077
   cd "$INCIDENT_ROOT"
   git clone --mirror https://github.com/Youth-Red-Cross-VEC/LifeConnect.git original.git
   git -C original.git fsck --full
   git -C original.git for-each-ref --format='%(refname) %(objectname)' > original-refs.txt
   git clone --mirror --no-local original.git scrub.git
   ```

4. Incident investigator and second reviewer prepare an absolute-path removal inventory and a replacement expressions file outside both mirrors. Include source_db.sql and every confirmed historical rename or copy. Each removal-file line is a reviewed repository path. Each replacement line follows git-filter-repo's expressions format. The investigator must check binary and renamed content separately. Repository administrator runs one reviewed invocation in the disposable mirror.

   ```bash
   git -C scrub.git filter-repo --invert-paths --paths-from-file "$REMOVAL_PATHS" --replace-text "$REPLACEMENTS"
   git -C scrub.git fsck --full
   gitleaks git scrub.git --log-opts="--all --full-history" --redact=100 --no-banner
   git -C scrub.git for-each-ref --format='%(refname) %(objectname)' > scrubbed-refs.txt
   ```

5. Incident investigator independently checks the scoped personal-data patterns and all retained refs. A scanner pass alone cannot close exposure. Service owners rotate every affected credential and verify old sessions fail. Repository administrator obtains a second review of branch/tag mappings and coordinates temporary protection exceptions, then updates only the authorized refs.

   ```bash
   git -C scrub.git remote add incident-origin https://github.com/Youth-Red-Cross-VEC/LifeConnect.git
   git -C scrub.git push --force incident-origin 'refs/heads/*:refs/heads/*' 'refs/tags/*:refs/tags/*'
   ```

   The refspecs above require approval covering every branch and tag in the mirror. Obtain a narrower reviewed refspec if approval covers fewer refs. GitHub Support and fork owners must address cached objects, pull-request refs and external copies. Repository administrator restores protections immediately afterward.

6. Every contributor re-clones after the administrator announces the approved cutover. Review uncommitted work as patches before applying it to a fresh clone. Incident investigator scans a fresh remote mirror, verifies changed refs and records remaining external copies. College data owner owns incident closure and evidence retention.
