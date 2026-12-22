# Schoolix Redis cache and rate limiting

## Endpoint audit and implementation scope

The [endpoint inventory](api-endpoint-inventory.csv) enumerates 184 registered FastAPI method/path pairs and eight GET/HEAD pairs for OpenAPI and documentation routes. It includes the hidden `/api/subjects` and `/api/result-criteria` aliases, the voucher alias, endpoint handlers, authentication dependencies, route-level role gates, explicit handler checks, tenant scope, static SQL operation indicators, freshness, caching classification, and rate category. SQL indicators and reachable helpers are a static source review, not measured SQL counts. Database-dependent branches and lower-level helpers can issue further queries.

The existing authentication dependency loads current membership and checks subscription and staff routes on every protected request. Specific endpoints additionally enforce financial permissions, admin/superadmin checks, class assignment and ownership checks. In particular, the current staff route gate excludes accountants and teachers from the regular dashboard HTTP endpoint. The dashboard handler nevertheless retains its role-aware filtering and redaction for its existing callers. This rollout does not expand that access.

Implementation stages: reuse the pooled Redis connection, allowlist two cache reads, install transactional revision triggers, add an atomic categorized rate limiter, validate isolation and the existing routes, measure locally, and enable explicitly after deployment review.

| Endpoint | Scope / rationale | TTL | Handler SQL statements |
| --- | --- | ---: | ---: |
| `GET /dashboard/stats` | Authorized aggregates and chart data. Key includes school, user, role, membership, session, calendar context, year and exam day. | 30 seconds | 5 → 1 on hit (4 → 1 for teacher handler) |
| `GET /exam-timetable/options` | Academic-year, published/draft exam and paper lookup. Key includes school, user, role and requested academic year. | 120 seconds | 3 → 1 on hit with selected year, 4 on miss |

The remaining reads use SQL. Fees, payment balances, receipts and previews, individual students, withdrawals, attendance, results and DMCs, employee/payroll records, detailed reports, account information, invitations, superadmin records, and all mutations or export generation are excluded from response caching. The other academic configuration endpoints generally use a single query or have additional invalidation/scope requirements. `GET /result-criteria` may create a default and commit, so it is not a pure read. `GET /reports/options` already uses one lookup query after session resolution. Reports and exams that reveal individual results should remain live until a separate authorized review justifies caching them. No authentication or subscription response is cached.

The existing performance review identified repeated remote round trips rather than a uniquely slow dashboard query (all 11 previous queries took approximately 272 ms). Existing PostgreSQL pooling enables `pool_pre_ping`; reuse remains in place. The current dashboard's combined queries are retained. The student list still runs a count and a paginated query, and classroom listing hydrates enrolled rows to count them. These remain future SQL optimization candidates. Other endpoint N+1 or index findings require representative traces or query plans. Existing migration/model definitions include enrollment unique student/session, daily attendance uniqueness, organization/member ownership and timetable organization/date indexes. The fee transaction ownership index starts with organization/student/session and does not directly cover organization/session/date aggregate filtering. Live production PostgreSQL indexes and query plans were not inspected, so no new index migrations are proposed here.

The [model index inventory](database-index-inventory.csv) covers 46 SQLAlchemy tables and lists their declared indexes, primary and unique constraints, and foreign-key column groups without a matching leading index in model metadata. Those entries are candidates for `EXPLAIN`/catalog review rather than recommendations to create every listed index.

## Freshness, isolation and write invalidation

Private cache access occurs inside the existing authenticated handlers. Cache keys use `schoolix:<namespace>:v1:cache:org:<id>:<scope>:<revision>:<sha256 of normalized role/user/parameters>`. There are two independent scopes, `dashboard` and `exam_options`. The namespace is explicit when configured and defaults to Railway's environment ID if supplied by the runtime, or `local` otherwise. Keys do not contain names, emails, tokens, passwords, or unvalidated client-supplied tenant IDs. Financial aggregates are written after the existing redaction check. Query parameters and attendance time/calendar context are normalized before hashing. The exam-day and financial-year dimensions prevent reuse across date boundaries.

Alembic revision `y94fa925e721` creates `schoolix_cache_revisions` and deferred PostgreSQL constraint triggers. This migration is needed because Redis alone cannot atomically coordinate invalidation with a PostgreSQL commit, particularly when Redis is unavailable during a write. The table contains only organization ID, cache scope, opaque revision and transaction ID. PostgreSQL RLS is enabled and public, anon and authenticated roles have no table or trigger-function grants. The existing backend owner/authorized database role must be able to read the table. The existing data tables and their permissions are unchanged.

| Database write source | Scope invalidated |
| --- | --- |
| New/deleted organizations, sessions, classrooms, grades, terms, exams, exam papers | Dashboard and exam options |
| Organization members, students, enrollments, attendance, timetable entries | Dashboard |
| Fee transactions, expenses, salary payments | Dashboard |
| Subjects | Exam options |

The revision triggers cover inserts, updates and deletes including ORM bulk operations, direct SQL, promotion, withdrawals, imports, invitations, payroll and fee collections. Enrollment and attendance ownership is resolved from the academic session, exam paper ownership from its exam. Both old and new owner IDs are considered if an ownership field changes. Repeated row events in one transaction share a revision. Rollback preserves the old revision. Once a transaction commits, requests discover the new revision in SQL and cannot reuse a prior Redis entry. If a delayed request repopulates an old key, later requests still use the current revision. Older entries expire naturally, so no key scans or global cache clearing are needed. As with ordinary SQL reads, a request already in flight when a write commits can complete with its earlier view. Requests starting after the commit use the new revision. Keep PostgreSQL triggers enabled; disable cache during database restores, bulk `TRUNCATE`, disabled-trigger maintenance, or schema rollback, and change the namespace after restoring a database snapshot.

The revision rows serialize commit-time invalidation per organization/scope. Multi-school write transactions should acquire school scopes consistently. Monitor write latency and deadlocks during large imports or concurrent administrative operations. The triggers intentionally fail the database transaction if revision updates fail; otherwise a successful business write might leave stale financial aggregates accessible. This is a database invariant and does not require Redis connectivity.

## Rate limits

When `REDIS_RATE_LIMIT_ENABLED=1`, a shared FastAPI dependency checks the category before the endpoint executes. Every application route has a category except disabled signup and the two existing request-limited endpoints. Framework documentation routes have no database access and are outside the application limiter. Alias routes share their categories. Redis executes a token bucket atomically using its own clock and expiring keys. Limits are per category, shared across routes and workers, with the listed capacity available as an initial burst and a steady refill over the specified window.

| Category | Initial capacity / refill window | Identification | Redis outage |
| --- | --- | --- | --- |
| Login | 20 / 60 seconds | Resolved client IP | 503, retry after 5 seconds |
| Refresh | 120 / 60 seconds | Resolved client IP | 503, retry after 5 seconds |
| Password change / employee reset | 5 / 300 seconds | Signed user ID, otherwise IP | 503, retry after 5 seconds |
| Public signup-policy | 60 / 60 seconds | IP | Serve normally |
| General authenticated | 300 / 60 seconds | Signed user ID, otherwise IP | Serve normally |
| Expensive dashboard/reports/generation/fee preview | 60 / 60 seconds | Signed user ID, otherwise IP | Serve normally |
| Uploads, exports, receipts and PDFs | 20 / 60 seconds | Signed user ID, otherwise IP | Serve normally |
| Administrative endpoints | 100 / 60 seconds | Signed user ID, otherwise IP | Serve normally |
| School requests and invitation acceptance | 5 / 900 seconds (existing shared fixed window) | IP | 503 (existing behavior) |

Limits are configurable with `REDIS_RATE_<CATEGORY>_LIMIT` and `REDIS_RATE_<CATEGORY>_WINDOW`, e.g. `REDIS_RATE_LOGIN_LIMIT=20`, `REDIS_RATE_LOGIN_WINDOW=60`. The existing school-request limiter retains 5 attempts per 900 seconds and is independent of the new flag. Its environment namespace is now explicit. All exceeded limits return the existing `{"detail": "..."}` error shape, HTTP 429 and `Retry-After`. Authenticated identifiers come from a cryptographically validated access-token account ID; these IDs are globally unique and quotas survive tenant/role changes and token refresh. This token decoding only selects a quota. Normal database-backed authentication and permissions still execute. Unauthenticated requests use a hash of `request.client.host`; raw forwarding headers are ignored. Configure Uvicorn `FORWARDED_ALLOW_IPS` only with the actual trusted ingress addresses/ranges for the deployment. Enabling the new limiter with `*`, `0.0.0.0/0` or `::/0` fails startup, since these permit arbitrary forwarding-header spoofing. Check that Railway resolves real client IPs before relying on shared-IP login and request limits; misconfigured proxies can group an entire school behind one quota.

## Redis configuration and rollout

The existing synchronous pooled `redis_client` is reused throughout, matching the synchronous SQLAlchemy routes and FastAPI threadpool dependencies. No new packages or duplicate client pools are required. Timeouts default to 0.3 seconds to connect and 0.5 seconds per operation, with no automatic retries and 32 pooled connections per process. Configure `REDIS_CONNECT_TIMEOUT`, `REDIS_SOCKET_TIMEOUT` and `REDIS_MAX_CONNECTIONS` as needed. Cached values are limited to 128 KiB and all cache and limiter keys expire. Cache failures log a throttled warning, briefly pause further cache operations for five seconds, and return the fresh SQL response; the limiter has its own failure policy.

### Local Docker Compose

Compose now defines a private Redis service with no published port, `128mb` maximum memory, `noeviction` and append-only persistence. The backend receives `REDIS_URL=redis://redis:6379/0` and `SCHOOLIX_REDIS_NAMESPACE=local`. It defaults to enabling the new limiter in Compose, while caching stays disabled until the revision migration is installed. Normal `.env` or direct backend runs keep both flags off unless explicitly enabled. The existing school-request limiter remains active.

For local testing, point `DATABASE_URL` at a **disposable local PostgreSQL database**, build your backend image, review/apply its migrations, and start Compose. To apply only the new revision when the disposable database is already at `x83ef814d610`, run `docker compose run --rm backend alembic upgrade y94fa925e721`. Set `REDIS_CACHE_ENABLED=1` only when the schema is ready. The backend verifies that all 16 revision triggers are enabled at startup and falls back to live SQL if the revision schema is unavailable; restart after correcting the database schema to enable caching. Use `docker compose exec redis redis-cli ping` to check local connectivity.

### Railway (manual deployment)

1. Review the migration revision chain and the generated SQL. Take the normal database backup and migration review steps. Apply the new revision as a separate controlled operation. The migration has been exercised in disposable PostgreSQL, not against production Supabase.
2. Configure Railway's backend variables using the existing private Redis service connection URL. Required values for rollout are `REDIS_URL` (private service URL), `SCHOOLIX_REDIS_NAMESPACE=production` (use a unique name per environment), `REDIS_RATE_LIMIT_ENABLED=1`, and `REDIS_CACHE_ENABLED=1` after the migration is installed. Do not expose Redis publicly. Set the verified proxy allowlist as described above.
3. Configure Redis maximum memory and use `noeviction`, with enough headroom for rate-limit keys. Evicting rate-limit keys under memory pressure can reset quotas. If memory is full, cache writes fall back to SQL and security-critical rate-limit requests fail closed. Enable persistence consistent with the platform's operational policy; Redis restarts without persisted keys reset quotas.
4. Deploy the backend manually. Check the startup logs for missing revision triggers. Open the dashboard twice without changing school data, with `SCHOOLIX_DASHBOARD_TIMING=1` temporarily enabled, and compare query counts and route duration. Check browser Network timings independently. Repeat after a synthetic staging write to confirm the response is refreshed.

From the backend service terminal, Redis connectivity can be checked without printing its URL or credentials using `python -c "from app.db.redis import redis_client; print(redis_client.ping())"`. For monitoring, inspect `redis_client.info('stats')` and `redis_client.info('memory')` in a private terminal, especially keyspace hits/misses, rejected connections, evictions and memory usage. Set `REDIS_CACHE_LOG_HITS=1` temporarily to emit application cache hit/miss logs at INFO level without key values; warnings report cache outages, and rate-limit logs report categories and failures without user identity. The Redis-wide keyspace counters include other Redis operations, unlike the application cache logs. Monitor 429/503 rates and adjust category limits based on actual traffic.

Rollback: disable `REDIS_CACHE_ENABLED` and restart the backend first. Disable the new rate limiter via `REDIS_RATE_LIMIT_ENABLED=0` only if needed; this restores the previous behavior while preserving the existing school-request limiter. To remove the revision schema, turn off caching across all backend replicas, then review and run the migration downgrade. Existing cached entries expire automatically. The cache is an optimization and requires no changes to frontend code or client response shapes.

## Measured benchmark (disposable local PostgreSQL and Redis)

The integration suite ran on a dedicated local PostgreSQL 18 cluster and a temporary Redis 7 container, using synthetic student/school data. The measured production baseline from earlier logs was 5.52 s browser response and 3.033 s backend route, before the previous SQL reduction from 11 to 5/4. Production was not contacted or deployed during this task.

| Measurement | Uncached | Cached | Notes |
| --- | ---: | ---: | --- |
| Dashboard internal SQL statements | 5 | 1 | One membership + revision lookup on a hit; 5 on miss |
| Dashboard direct route median | 8.29 ms | 1.23 ms | 15 samples each, PostgreSQL |
| Dashboard first miss | — | 29.42 ms | One cold sample; includes Redis access/write |
| HTTP route SQL including authentication/session | 8 | 4 | TestClient, real Redis token-bucket enabled in both |
| HTTP route median | 16.89 ms | 8.19 ms | 10 samples each |
| Redis ping / rate limiter median | — | 0.45 / 0.53 ms | Local loopback |
| Cache reads in controlled benchmark | — | 15 hits / 16 reads | 93.75% controlled workload, not a production hit rate |

At the earlier 272 ms per SQL round-trip measurement, removing four route statements could save approximately 1.09 seconds on a warm admin hit before Redis overhead. This is an estimate; production network latency, missed keys, concurrent updates and database pool checkout costs need live measurement. The uncached path retains the previous combined-query optimization. Cache miss latency may be higher than the uncached path, particularly on a cold Redis connection. The standalone rate limiter adds a Redis operation per category check. There is no production before/after browser result yet.

The broader regression suite identified three pre-existing failures, reproduced against an isolated archive of commit `a00dce2`: the invitation-list test expects ORM objects although the endpoint now returns dictionaries, the result-list query-budget assertion expects four queries and receives five, and the fee-ledger test expects numeric values although the API returns decimal strings. These are unrelated to the Redis changes.

Final validation: all 16 Redis/PostgreSQL integration tests passed, including concurrent committed writes, a real fee collection and idempotent replay, tenant and role isolation, cache expiry, stale-reader race, HTTP authentication and subscription checks, Redis failure handling, real concurrent limiter calls and HTTP 429. The broader SQLite run completed 161 tests (131 passed, 27 skipped, 3 pre-existing failures). The focused SQLite security/onboarding/dashboard/cache run completed 51 tests (43 passed, eight requiring external services skipped). Compose configuration and offline migration SQL validated. The temporary PostgreSQL and Redis test services were stopped and removed.

### Files

- Created: `app/models/cache_revision.py`, `app/services/api_cache.py`, `app/services/api_rate_limit.py`, `alembic/versions/y94fa925e721_api_cache_revisions.py`, `tests/test_api_redis.py`, `docs/api-endpoint-inventory.csv`, `docs/database-index-inventory.csv`, `docs/redis-performance.md`.
- Updated: `app/db/redis.py`, `app/main.py`, `app/models/__init__.py`, `app/routers/dashboard.py`, `app/routers/exam_timetable.py`, `app/services/dashboard_attendance.py`, `app/services/school_registration.py`, and root `compose.yml`.
