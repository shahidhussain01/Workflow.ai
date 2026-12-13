# Architecture

React + TypeScript dashboard -> FastAPI REST API -> SQLite now, PostgreSQL target

Modules: auth with admin/member roles, customers, projects, tasks, invoices,
CSV import with per-row errors, dashboard statistics, English/German summary,
audit log.

Every business record is filtered by owner; tenant isolation is covered by an
automated test. The summary uses aggregate numbers only, never customer names
or emails. Docker Compose defines PostgreSQL with a health check; the live
PostgreSQL migration is not done yet.

Next: PostgreSQL migrations, screenshots and demo, Kaggle AI analytics.
