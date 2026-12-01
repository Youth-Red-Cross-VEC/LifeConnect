# LifeConnect monitoring and operations

Use a TLS availability check and the host's existing monitoring and alert delivery. Run the service and resource checks below from the deployment host. An Operations owner must approve the provisional thresholds, log retention, on-call roster and alert delivery before release. Staging must record the first end-to-end alert rehearsal.

## Logs and support references

- The edge writes JSON with UTC-offset timestamp, traffic class (`api` or `web`), HTTP status, response bytes, total seconds, upstream status and seconds, and the upstream request ID when available. The access log excludes client addresses, paths, queries, request headers and bodies. Unproxied errors retain status and timing. Nginx sends HTTP-context error diagnostics to `/dev/null` because they can include raw request lines. Main process diagnostics and `nginx -t` still support startup and reload troubleshooting. [Nginx error logging](https://nginx.org/en/docs/ngx_core_module.html#error_log)
- The deployed Python services write JSON events. The API creates a new `X-Request-ID` for each request. Its request event contains the declared route template and operation, a normalized HTTP method, HTTP status and elapsed milliseconds. The template can omit the router prefix and is `unmatched` when routing did not reach an endpoint. Use the response header to find the edge and API events. For an application error, the existing `error_id` in the response body also appears in its diagnostic event. Exception logs use fixed descriptions and exception types. Deployed Python logging omits tracebacks, and Uvicorn's access log is disabled.
- PostgreSQL retains terse `FATAL` and `PANIC` messages. Failing SQL statements are logged only at `PANIC` severity. Use the API diagnostics and aggregate database counters for routine errors and performance investigations. Keep engine and migration diagnostics restricted to operators. An approved private diagnostic session is needed for deeper investigation with synthetic data. [PostgreSQL 16 logging](https://www.postgresql.org/docs/16/runtime-config-logging.html)
- Compose uses Docker's `local` driver with `max-size: 10m` and `max-file: 3` per production service container. This is a size cap, so time retained varies with traffic and container replacement. Read with `docker compose logs`. Access to Docker remains limited to trusted operators. If a collector is approved, export only allowlisted structured fields and aggregate counters. Keep raw engine, migration and SMTP diagnostics out of shared dashboards. A provisional starting point for approved sanitized aggregate retention is 14 days. [Docker local log driver](https://docs.docker.com/engine/logging/drivers/local/)

Never include credentials, access or refresh tokens, OTPs, personal data, certificate contents, raw request targets or full exception payloads in alerts, dashboards or tickets. Review access and retention with the data owner. Preserve records subject to an incident hold.

## Health, resource and job checks

Run from the repository root on the authorized production host using Bash or compatible shell. Use the `lc_staging` wrapper from the staging guide for staging. The JSON examples use `jq`. [Staging wrapper](STAGING.md#validate-migrate-and-start)

```sh
: "${LIFECONNECT_ENV_FILE:?Set the protected production operator env file path}"
: "${LIFECONNECT_URL:?Set the authorized HTTPS origin without a trailing slash}"
lc() {
  docker compose --env-file "$LIFECONNECT_ENV_FILE" -f docker-compose.yml -f docker-compose.prod.yml "$@"
}

curl --fail --silent --show-error --connect-timeout 3 --max-time 8 \
  --output /dev/null --write-out 'health=%{http_code} seconds=%{time_total}\n' \
  "$LIFECONNECT_URL/api/v1/health"
lc ps
ids=$(lc ps -q)
[ -n "$ids" ] && docker stats --no-stream $ids
lc exec -T frontend wget -qO- http://127.0.0.1:8081/healthz
lc exec -T frontend nginx -t
```

The edge probe checks Nginx on its container loopback interface. The public `/api/v1/health` checks API readiness through TLS and Nginx. It exercises shared rate limiting before testing PostgreSQL with `SELECT 1`. A Redis outage or unavailable database returns 503 during the normal readiness failure path. A running container or PostgreSQL's TCP readiness alone cannot establish successful application queries. Use the separate Redis and PostgreSQL checks to locate the failure. Probe rate must fit the API limit when several checks share an egress address.

### API availability, error rates and latency

```sh
lc logs --no-color --no-log-prefix --since 5m frontend | jq -Rs '
  split("\n") | map(fromjson?) | map(select(.traffic == "api")) as $api |
  ($api | map(.seconds) | sort) as $latency |
  {requests: ($api|length), errors: ($api | map(select(.status >= 500 and .status < 600)) | length),
   limited: ($api | map(select(.status == 429)) | length),
   p95_seconds: (if ($latency|length) > 0 then $latency[((($latency|length) * 0.95 | ceil) - 1)] else null end)}'
```

Monitor the external probe independently of traffic. API edge latency includes proxying and client transfer. Use the safe API route event to narrow a slow operation. Edge 502 or 504 with no request ID can indicate a failure before the API responded. Container replacement and log rotation can truncate a sample. Treat missing sample data as a monitoring problem and compare with the independent probe.

### PostgreSQL, Redis and certificate storage

```sh
lc exec -T postgres sh -ec 'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT numbackends, current_setting('max_connections')::integer AS max_connections,
       pg_database_size(current_database()) AS database_bytes, deadlocks,
       xact_commit, xact_rollback
FROM pg_stat_database WHERE datname = current_database();
SQL
lc exec -T postgres sh -ec 'df -P "$PGDATA"'
lc exec -T redis sh -ec '
  export REDISCLI_AUTH="$(cat /run/secrets/lifeconnect_redis_password)"
  redis-cli -h 127.0.0.1 -e ping
  redis-cli -h 127.0.0.1 -e info | grep -E "^(connected_clients|maxclients|used_memory|maxmemory|evicted_keys|rejected_connections|loading|aof_last_bgrewrite_status|aof_last_write_status):"
'
lc exec -T redis df -P /data
lc exec -T api sh -ec '
  path=/code/app/static/images/certificates
  test -d "$path" && test -r "$path" && test -w "$path" && test -x "$path"
  df -P "$path"
  du -sk "$path"
'
```

Trend changes in PostgreSQL rollbacks and deadlocks and watch storage free space, including the Docker volume filesystem. Compare database-wide connection counts with the server limit and the pool budget across API workers, scheduler, migration jobs and reserved operator capacity. Check Redis memory against `maxmemory`, rejected connections, AOF write/rewrite status and free disk. Evictions should stay at zero with `noeviction`. Avoid `MONITOR` and full key listings. Space and permission checks on certificate storage are separate from an authenticated synthetic generate/download rehearsal in staging.

### Scheduler and email

```sh
lc ps scheduler
lc logs --no-color --no-log-prefix --since 28h scheduler | jq -Rc '
  fromjson? | select(.event == "Scheduled job outcome") |
  {timestamp, job_id, outcome, scheduled_at}'
lc logs --no-color --no-log-prefix --since 15m api | jq -Rc '
  fromjson? | select(.logger == "app.services.email_service" and (.level == "error" or .level == "warning")) |
  {timestamp, level, event, request_id}'
```

Expect one successful completion per day per scheduler job. `expire_blood_requests` and `activate_donor_status` are scheduled at 00:00, `purge_expired_auth_records` at 00:02, and `purge_old_certificates` at 00:04 in `SCHEDULER_TIMEZONE`. `failed`, `missed`, `skipped_overlap` and `skipped_lock` need investigation. A successful event follows transaction completion. Lock skips and duplicate schedulers can mask missing work. Jobs are held in memory, so the scheduler can be running after downtime with no record of an entire missed window. A collector should track last success per job and send a missing-signal alert when no result arrives. Check warnings about erasure cleanup separately because an individual file can remain queued for retry after a successful job run.

SMTP acceptance means the relay accepted the submission. Inbox delivery, bounces and suppressions require the approved provider's delivery metrics. Monitor partial acceptance and ambiguous transport failures. Investigate against the provider record before resending. Existing in-process tasks can lose work during a crash. Consult the remediation backlog before depending on mail as the only notification channel.

## Provisional alert thresholds

| Signal | Starting condition | First owner |
| --- | --- | --- |
| External HTTPS readiness | Three consecutive failures at 30-second intervals, or any public TLS validation failure | Operations on-call |
| API errors and latency | More than 2% 5xx in five minutes with at least 50 API requests, or p95 above 1 second for ten minutes with at least 50 requests per five-minute window | API and Operations |
| Authentication and rate limiting | 429 responses above the established baseline for ten minutes, repeated refresh reuse alerts, or any sustained `Rate limit storage unavailable` event | Application security and Operations |
| PostgreSQL | Connections above 80% for ten minutes, free space below 20%, or sustained increase in rollbacks or deadlocks | Database administrator |
| Redis | Three consecutive failed probes, memory above 80% of `maxmemory` for ten minutes, rising rejected connections or any AOF error or eviction | Operations |
| Scheduler | Scheduler process exits, a job fails or misses, or any expected job has no success in 26 hours | Application and Operations |
| Certificate storage | Free space below 20%, failed permissions or staging generate/download smoke check, or recurring erasure-file retry warning | Operations and privacy owner |
| Email | Three failures or partial accepts in 15 minutes, or a failed approved synthetic handoff | Application and mail provider owner |

Use an approved alert channel independent of application SMTP. After approving owners, record a primary and backup recipient for each service, an acknowledgement window, and the escalation contact. A provisional starting point for an availability or suspected privacy incident is to notify the primary immediately and escalate to the backup after 15 minutes without acknowledgement. Route suspected exposure immediately to the security and privacy owners through the incident procedure. [Incident procedure](HISTORY_SCRUB.md)

## Incident troubleshooting and staging rehearsal

1. Record UTC start time, affected service, current release and last known good probe. Check external HTTPS, `lc ps`, the edge loopback probe and Nginx syntax. If the edge is healthy, check API readiness, Redis and PostgreSQL individually. Compare error rates and timings with the previous window.
2. Follow a failing request with a server-generated request ID. Keep customer details and raw request or provider diagnostics out of the incident ticket. If certificate operations fail, check volume mount, UID and free space before a synthetic write in authorized staging. If mail fails, check provider authentication, TLS and relay status using synthetic recipients in staging.
3. If a job is late, check the scheduler container, timezone, job outcome and database readiness. Confirm that just one scheduler is running. When evidence of a missed run remains, ask the job owner to authorize a controlled recovery. Capture the outcome and validate changes before closing the alert.
4. On isolated staging, use synthetic data to rehearse a Redis outage and recovery, a controlled scheduler failure, a mail rejection and an API request error. Verify that each signal reaches the assigned recipient, records an acknowledgement and clears after recovery. Check rotation with enough synthetic log volume to cross `max-size`, and verify that no private test markers enter retained access logs, alert payloads or dashboards. Store only redacted evidence and approved run metadata.

Compose model checks and local fixtures can establish signal contents. Delivery, host retention, clock alignment, alert acknowledgement, volume metrics and fault behavior across the full Linux stack require the staging rehearsal. [Staging deployment](STAGING.md)
