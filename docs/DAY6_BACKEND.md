# Day 6 — FastAPI, SQLite and frontend integration

## Learning objectives
Understand frontend vs backend, JSON requests and responses, relational data, SQL transactions, one-operation-one-effect retries, and why official sales and profit calculations belong on the backend.

## Scope and engineering decisions

Day 4 proposed PostgreSQL, tenant isolation, role enforcement and a full order lifecycle. Today uses **SQLite** for local development so no database server installation is needed. This is a single-company teaching prototype with no authentication or authorization; only run it on localhost with fictional data. Later milestones can migrate to PostgreSQL and implement real memberships and security. Do not deploy the demo publicly or enter actual customer information.

Existing fictional Day 5 records are imported on the first run. The demo date remains December 18, 2026, and the currency is USD. Historical rows are illustrative fixtures, not an accounting ledger. The initial stock snapshot is treated as the opening stock movement; later movements reconcile against it. A new demo sale represents one product, immediately fulfilled, with no discount, actual payment, reservation or shipping. Only a new demo sale can be returned once, in full, on the fixed demo day, as resellable merchandise. The demo therefore excludes returned sales from net sales and gross profit; partial returns, different return dates, inspection, taxes, expenses, payment processing and cancellation/fulfillment workflows are future work. Gross profit is not net profit.

## Run on Windows (PowerShell)

Extract the Day 6 ZIP into your existing Desktop `bizpilot-ai` project. Copy/merge the contents of the ZIP (not an extra parent folder). The ZIP contains the updated frontend source, backend, this document and an updated README; accept file replacement after backing up any personal edits. Keep your existing .git folder and Day 4/5 docs. Close any Day 5 Vite server with Ctrl+C.

### Terminal 1 — backend

```powershell
cd "$HOME\Desktop\bizpilot-ai\backend"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Leave the terminal running. FastAPI provides interactive API documentation at http://127.0.0.1:8000/docs. The database is automatically created in `backend/data/bizpilot.sqlite3` and seeded once; it persists between restarts. A fresh local database starts with 562 stock units, including 186 Essential Crew Tee units and nine Coastal Linen Shirt units. The server only listens on the local loopback address. Do not change that.

### Terminal 2 — frontend

Open a new terminal with **Terminal > New Terminal**.

```powershell
cd "$HOME\Desktop\bizpilot-ai\frontend"
npm ci
npm test
npm run build
npm run dev
```

Open http://127.0.0.1:5173/ in Chrome. If Vite chooses another port, open the exact address it prints. Keep both terminals running. Stop each server with Ctrl+C when finished.

## Data and API flow

```mermaid
flowchart LR
    U[Demo user] --> R[React frontend]
    R -->|JSON request via Vite proxy| F[FastAPI]
    F --> L[Validation and reporting]
    L --> S[(SQLite)]
    S --> L
    L --> F
    F -->|JSON response| R
```

The frontend no longer uses the hardcoded Day 5 array for its dashboard; `frontend/src/data.ts` remains as the earlier regression-test fixture. The server computes net sales, gross profit, counts, chart series, product reports and customer totals in a single database read transaction. The UI refreshes the snapshot after a sale or return and can export the selected report. It does not silently fall back to mock data when the API is offline. Data is refreshed by requests, not by a real-time push service.

### Tables

| Table | Purpose |
|---|---|
| customers | Fictional customer IDs and names |
| products | SKU, prices, costs, and current inventory |
| orders | Single-product sale records with historical unit price, unit cost and status; foreign keys to customer and product |
| operations | Unique operation key, normalized request and saved response |
| stock_movements | Opening snapshot and subsequent positive/negative stock changes, linked to orders and request keys |
| metadata | Seed initialization marker |

The Day 4 design contains other planned tables, including businesses, memberships and order items. The local simplified schema does not implement them yet.

### API endpoints

| Method and path | Function |
|---|---|
| GET /api/health | Confirms the local API responds |
| GET /api/dashboard?days=30 | Reads a full reporting snapshot for 7, 30 or 90 days |
| POST /api/demo/sales | Record an immediately completed fictional sale (product ID, customer ID, quantity, operation key) |
| POST /api/demo/sales/{order_id}/return | Record a qualifying full same-day return (operation key) |

Expected errors: 404 unknown customer/product/order, 409 insufficient stock or an incompatible operation/status, 422 invalid inputs, 503 temporarily unavailable database. Prices and costs come from the database, not from user-submitted data.

### Atomic mutations and retry behavior

A write uses `BEGIN IMMEDIATE` to serialize SQLite writes, checks available stock, decrements stock using a conditional update, creates the order, stores the operation's response and inserts a movement, then commits. An exception rolls back every change. Retrying a successful mutation with the same key and same payload returns that stored response. A different payload with the same key is rejected. For a return, the transaction verifies the sale is eligible, changes its status and increases available stock exactly once.

The browser saves a pending operation with its unique ID in session storage before sending it. If the response is lost, **Retry operation** reuses the original key even after reloading the same tab. Closing the tab or clearing browser storage may lose that pending key; robust multi-device recovery, authentication, request timeouts and a server-side order lookup/reconciliation workflow are later tasks. Do not treat this as a financial settlement system.

## Practical exercises

1. Open **Overview**. Note total units and net sales.
2. Open **Orders**, select Essential Crew Tee, choose a fictional existing customer, enter 5 and click **Record demo sale**.
3. In Inventory, look up the tee. Fresh database: 186 → 181. Overall stock: 562 → 557. Net sales rise by $160 and gross profit by $95. One new completed order exists.
4. Return that same demo order using **Confirm full demo return**. Stock returns to 186 and the same-day sale's contribution to net sales and gross profit is reversed. Returns increase by one.
5. Try to sell Wide Leg Trousers (zero stock). Verify the error and that no order or stock change appears.
6. Restart the backend and reload the frontend. The recorded order/return history persists.
7. While viewing the API docs, expand GET /api/dashboard, select Try it out, set days=7, then Execute. Observe the JSON response.
8. Explain why the backend, not the AI or the browser, must control stock and money.

## Validation in the development environment

- 12 backend tests passed, including baseline parity, reports, persistence, invalid data, conditional stock deduction, duplicate-retry safety, return prevention, rollback, concurrent sales and movement reconciliation.
- 6 original Day 5 frontend calculation regression tests passed.
- TypeScript and Vite production build passed.
- Chromium end-to-end checks passed for loss-of-response retries after reload, live stock changes, full return, out-of-stock rejection, report export, responsive navigation and connection recovery. Windows environment verification remains for the learner.

`httpx` may cause a test-client deprecation warning with the pinned Starlette release; this does not invalidate successful tests. Requirements pin the tested direct dependencies and Starlette. They were tested with Python 3.12; the learner uses Python 3.13 and should run the suite locally. No real security or payments are tested.

## Publish after verifying locally

Stop any running servers. In a PowerShell terminal, run from the existing repository:

```powershell
cd "$HOME\Desktop\bizpilot-ai"
git status
git add README.md backend frontend docs/DAY6_BACKEND.md
git status
git commit -m "Day 6: Connect FastAPI and SQLite to business dashboard"
git push
```

Check that `backend/.venv`, `backend/data`, SQLite databases, `frontend/node_modules` and `frontend/dist` are not staged. No generated databases or credentials should be committed. The source fixture is fictional and is versioned intentionally.
