# BizPilot AI

**Status:** Day 4 planning baseline; no working application yet.  
**Product lead:** Raees Muhammad Ismail  
**Approach:** AI-assisted software engineering, with human review and testing.

BizPilot AI is a proposed business management dashboard for small retail businesses. It will bring products, inventory, orders, customer records and business performance together, then offer read-only AI insights.

## Initial release (MVP)

- Owner dashboard with net sales, gross profit, returns, sales trends and available stock.
- Product catalog, stock movements, order lifecycle and customer records.
- Employee accounts with limited access; draft order submission is proposed, subject to owner confirmation.
- Business-specific data isolation and audit history.
- Demo data only until security, privacy and deployment are independently reviewed.

Later releases will add grounded AI explanations, expense tracking and optional subscription billing. Real payment processing is excluded from the MVP.

## Proposed stack

React + Tailwind CSS (frontend), FastAPI (backend), PostgreSQL (database). An LLM API is planned for read-only interpretation after the deterministic business logic works. The final deployment provider has not been selected.

## Development documentation

- [Product requirements](docs/REQUIREMENTS.md)
- [Architecture and data model](docs/ARCHITECTURE.md)
- [API design](docs/API_PLAN.md)
- [Acceptance criteria and backlog](docs/ACCEPTANCE.md)

The documents are design proposals, not claims of implemented capabilities. Code, test automation and deployment will be added in later milestones.
