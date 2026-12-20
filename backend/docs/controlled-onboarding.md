# Controlled school onboarding

Public visitors use `/request-demo`. `POST /auth/signup` always rejects public
organization creation, regardless of the old signup environment flag.
Existing `/signup?invite=...` links redirect to invitation acceptance.

Requests are stored in `sales_leads`, with no tenant until provisioning.
Super Admin reviews the contact details, saves status `approved`, and explicitly
chooses **Create school & invite admin**. Creation seeds the existing grades and
result criteria and starts the existing three-day trial. The organization,
invitation, and lead linkage commit together. Existing activation/suspension
controls continue to apply. Duplicate retries return a conflict.

Share the returned invitation privately; it appears once. New invitation tokens
are stored as hashes, expire after seven days, and are consumed under a row lock.
Legacy tokens remain usable until their original expiry. Existing account holders
verify their current password; new accounts choose a password of at least eight
characters. Acceptance does not issue a session: users sign in through normal login.
An account already belonging to another school cannot join because current
authentication selects a single primary school.

Requests and invitation acceptance use the existing shared Redis rate limiter:
five attempts per client address in fifteen minutes; unavailable Redis fails closed.
Configure trusted proxies and REDIS_URL on the backend. No passwords are emailed.

Migration `x83ef814d610` extends the existing leads table. It follows the current
pending grade-snapshot revision `w72df703c509`; review that independent migration
before deploying the full chain. No migration was applied by this implementation.
Validate the migration and concurrent acceptance/provisioning on disposable
PostgreSQL before production rollout. Unit/integration tests use synthetic SQLite.

Request deletion is deliberately omitted to preserve review and organization linkage.
Rejected requests remain visible to Super Admin. Invitation delivery for newly
provisioned schools is a private handoff through the displayed link; automatic email
delivery is not claimed.
