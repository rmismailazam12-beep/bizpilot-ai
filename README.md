# BizPilot AI

**Status:** Day 9 authenticated local full-stack teaching prototype (fictional data only).  
**Product lead:** Raees Muhammad Ismail  
**Approach:** AI-assisted software engineering, with human review and testing.

BizPilot AI is a developing business management dashboard for small retail businesses. It will bring products, inventory, orders, customer records and business performance together, then offer read-only AI insights.

## Initial release (MVP)

- Owner dashboard with net sales, gross profit, returns, sales trends and available stock.
- Product catalog, stock movements, order lifecycle and customer records.
- Employee accounts with limited access; draft order submission is proposed, subject to owner confirmation.
- Business-specific data isolation and audit history.
- Demo data only until security, privacy and deployment are independently reviewed.

Day 8 adds grounded, owner-only business explanations. Later releases will add expense tracking and optional subscription billing. Real payment processing is excluded from the MVP.

## Stack

React + Tailwind CSS (frontend), FastAPI (backend), SQLite (local fallback) or PostgreSQL (Day 9 migration with forced row-level security on business tables). Day 8 supports local deterministic reports and an optional OpenAI Responses API explanation. The final deployment provider has not been selected.

## Development documentation

- [Product requirements](docs/REQUIREMENTS.md)
- [Architecture and data model](docs/ARCHITECTURE.md)
- [API design](docs/API_PLAN.md)
- [Acceptance criteria and backlog](docs/ACCEPTANCE.md)

- [Day 5 frontend milestone](docs/DAY5_FRONTEND.md)
- [Day 6 backend milestone (historical)](docs/DAY6_BACKEND.md)
- [Day 9 PostgreSQL migration and database setup](docs/DAY9_DATABASE.md)
- [Day 8 assistant setup, verification and limitations](docs/DAY8_AI_ASSISTANT.md)
- [Day 7 setup, authentication and access control](docs/DAY7_SECURITY.md)

## Current capabilities

The frontend retrieves server-calculated business metrics, inventory, fictional orders and customer records from the selected database. The local demo can register an immediately completed single-product sale, reject insufficient stock, retry a request without a duplicate sale, and record a full resellable return for a new demo sale. Changes persist across backend restarts. Day 7 adds two fictional businesses, four demo accounts, salted password hashing, expiring server-side sessions, role checks and tenant-scoped reads and writes. Owners can see reports and perform demo transactions; employees only read their own inventory. Use the **Day 9 setup** above. A new Day 7 database is seeded separately; the Day 6 database is left untouched and not migrated.

**Do not deploy this local demo publicly.** The demo credentials are deliberately public, sessions use loopback HTTP, tenant isolation uses application filters and, in PostgreSQL mode, additional forced row-level security on five business tables, and account management, production security, actual payment processing and a production-ready AI integration remain unfinished. Connection pooling, separate migration/runtime roles, independent security review and production deployment are still planned. Day 4 requirements and architecture documents describe the future design, not all implemented capabilities.

## Day 8 — Business assistant

The owner can request five supported report topics: sales, gross profit, inventory, returns and business summary. The server computes exact figures using tenant-scoped queries. The optional OpenAI mode receives only the preselected topic and aggregate fictional report data; it cannot read tables or trigger transactions. The free local mode makes no model calls. The existing Day 7 database is reused without resetting saved sales. See the Day 8 guide for the optional API configuration, test coverage and limitations.

## Day 9 — PostgreSQL and database isolation

PostgreSQL is opt-in: stop SQLite writes, back up the existing database, explicitly migrate to a new PostgreSQL database, and verify identical business figures. Saved orders, inventory, password hashes, operation keys and movements are preserved. Browser sessions are intentionally not copied. Tenant-scoped write locks prevent competing same-business sales and duplicate operation keys; read-only reports use repeatable-read snapshots. Five business-data tables enforce row-level policies on the dedicated non-superuser app role. See the Day 9 guide for local setup, tests, backups and limits. No automatic database switching or synchronization is provided.
