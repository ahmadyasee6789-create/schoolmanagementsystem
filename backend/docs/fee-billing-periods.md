# Fee billing periods

The canonical API billing identity is YYYY-MM. PostgreSQL stores the first calendar day of that month in StudentFee.billing_period. Payment dates remain independent transaction dates. Academic session IDs remain separate scope fields.

The existing month query parameter on fee generation, ledger, bulk vouchers and fee reports now accepts YYYY-MM. Older month names remain supported only when exactly one calendar month overlaps the selected session. Ambiguous names remain rejected. New clients send exact values and use session start/end dates to display month-year options, including partially covered first and last months.

Fee management continues to operate in the active academic session. Fee reports and student collection use their existing selected-session controls. No extra API requests are introduced.

No database migration or data backfill is needed for this change. The existing uq_student_fee_billing_period constraint protects organization/student/session/period uniqueness. Existing services retain enrollment validation, organization locks, allocation and partial-payment behavior, receipt numbering, and idempotency. Receipt reprints and vouchers display the stored billing year. Existing receipt snapshots and payment records are not rewritten.

Deploy backend support before the new frontend. A database must already have the existing billing-period schema and uniqueness migration applied. Any legacy database without billing_period requires separate data review and migration. Never infer ambiguous historical years from payment dates or the current year.

Validation uses synthetic SQLite fixtures. PostgreSQL-specific concurrent and migration tests require their disposable PostgreSQL test environment and are skipped by default. No live database was accessed or changed.
