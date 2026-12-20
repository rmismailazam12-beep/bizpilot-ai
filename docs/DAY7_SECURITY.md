# Day 7 — Authentication, permissions and business isolation

## Learning goals

- Authentication establishes the identity of the person making a request.
- Authorization determines what that identity is allowed to access or change.
- Tenant isolation means every business-owned record is scoped to the authenticated business.
- The server, not the browser or AI, must enforce these decisions.

## Important scope and migration decision

This is a localhost teaching application with fictional businesses, customers and orders. It is NOT ready to host publicly. The demo account credentials are intentionally public and embedded in the source so learners can switch roles. Never reuse them for a real service.

Day 7 creates a separate file at `backend/data/bizpilot_day7.sqlite3` and seeds Northline Outfitters and Harbor Studio on the first startup. The Day 6 database `backend/data/bizpilot.sqlite3` is intentionally **not migrated or deleted**. Your prior Day 6 demo transactions are not carried into the new multi-business database. Do not point BIZPILOT_DB at the old database. Keep both databases excluded from Git. Fresh Northline stock is 562 and Harbor stock is 30.

## PowerShell setup

Stop both Day 6 servers with **Ctrl+C** before extracting the update. Extract the Day 7 ZIP into your existing Desktop `bizpilot-ai` directory, replacing the existing source files after backing up personal changes. Keep your existing .git directory and prior docs. The archive does not include dependencies or generated databases.

### Terminal 1 — Backend
```powershell
cd "$HOME\Desktop\bizpilot-ai\backend"
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
If the existing virtual environment is missing, first run `python -m venv .venv`. The original Day 6 dependencies remain unchanged. The previous httpx test-client deprecation warning may appear; it is not a failed test. Leave the server running.

### Terminal 2 — Frontend
Use **Terminal > New Terminal**.
```powershell
cd "$HOME\Desktop\bizpilot-ai\frontend"
npm ci
npm test
npm run build
npm run dev
```
Open http://127.0.0.1:5173/ in Chrome. The Vite development port is fixed to 5173; if occupied, stop the old server first. Both servers listen locally. Production preview uses 4173, not 5173.

## Public demo accounts

Select the account shortcut on the sign-in form to fill the credentials, then click Sign in.

| Business | Role | Email | Password (public demo only) |
|---|---|---|---|
| Northline Outfitters | Owner | owner@northline.example | NorthlineDemo7! |
| Northline Outfitters | Employee | employee@northline.example | EmployeeDemo7! |
| Harbor Studio | Owner | owner@harbor.example | HarborDemo7! |
| Harbor Studio | Employee | employee@harbor.example | HarborEmployee7! |

Role policy: employees can view their own business product names, SKUs, categories, retail prices, stock and thresholds. They cannot access revenue, profit, customer or order history, record sales or returns, or change inventory. Owners keep the Day 6 dashboard and demo transaction functionality. Employee draft orders and management of user accounts are intentionally postponed.

## Implemented design

```mermaid
flowchart TD
    A[Sign-in form] --> B[FastAPI login]
    B --> C[Verify salted password hash]
    C --> D[Create random expiring session]
    D --> E[HttpOnly session cookie]
    E --> F[Validate session and active membership per request]
    F --> G{Allowed role?}
    G -->|No| H[403 Forbidden]
    G -->|Yes| I[Query authenticated business]
    I --> J[Return only permitted records]
```

- Each user's role and business membership are read from SQLite; credentials are checked against salted scrypt hashes (N=32768, r=8, p=3), not plain-text database values. Public demo account passwords are in seed code only; the hash format records algorithm parameters.
- A random session token is returned in an HttpOnly, SameSite=Strict cookie scoped to /api; only its SHA-256 digest is stored server-side. Tokens expire after eight hours, login rotates the current session and logout removes it. Membership deactivation denies the next protected request.
- Because this is loopback HTTP, the cookie deliberately does not use Secure. A real deployment must use HTTPS and Secure cookies. The API rejects unsafe methods from missing or unexpected Origin headers, including login/logout. TrustedHost restricts recognized local hosts (testserver is permitted for tests). This is a local origin policy, not a general deployment CSRF solution.
- Authorization obtains the business ID and role from the session; query parameters do not select the tenant. Unknown or cross-tenant resources return 404 for owner mutations. A 401 means no valid session; 403 means authenticated but not allowed (or a request-origin rejection).
- Products, customers, orders, movements and operation keys use tenant-qualified identifiers and database constraints. Reporting joins include business ID, as do all business reads and mutations. Northline and Harbor intentionally both have product P01, so tests exercise collision safety. Each business has its own prices, stock, orders, revenue and customer records.
- The browser sends an optional expected identity context to detect a stale tab when its shared session cookie changes. The header is only checked for equality with authenticated context and can never grant access. Pending transaction keys are separated per user/business in session storage. UI state clears on explicit logout or an unauthorized protected request, and account context is rechecked on window focus. Other already-open tabs may still show previously loaded data until focus/request; this is not a remote wiping mechanism.

## API endpoints
| Method | Path | Access |
|---|---|---|
| GET | /api/health | Public local health check |
| POST | /api/auth/login | Public, trusted local origin |
| GET | /api/me | Authenticated |
| POST | /api/auth/logout | Authenticated, trusted local origin |
| GET | /api/inventory | Owner or employee, own business |
| GET | /api/dashboard?days=30 | Owner, own business |
| POST | /api/demo/sales | Owner, own business |
| POST | /api/demo/sales/{order_id}/return | Owner, own business |

All unsafe API requests require an allowed Origin. Browser requests send it naturally. FastAPI documentation at http://127.0.0.1:8000/docs permits testing GET endpoints in the same signed-in browser (cookies are scoped by host/path, not port). Do not test with live customer records.

## Hands-on tests

1. Load the login page and try one incorrect demo password. Expected: invalid credentials, no dashboard.
2. Sign in as Northline owner. Expected: the full dashboard, 562 available units in a fresh database.
3. Record a five-unit Essential Crew Tee demo sale; stock changes from 186 to 181. Sign out.
4. Sign in as Northline employee. Expected: stock is 181 for that shirt but no financial reports or write controls. Open http://127.0.0.1:8000/api/dashboard in the same browser. Expected: JSON "Owner permission required." and status 403.
5. Sign out and sign in as Harbor owner. Expected: Harbor Studio and its own stock (30 units before any Harbor sale). No Northline product or customer appears. The shared P01 product ID has a different name and price.
6. Sign out and open http://127.0.0.1:8000/api/dashboard again. Expected: JSON "Sign in to continue." and status 401.
7. Sign back in as Northline owner, return the new demo order (only full same-day resellable returns are supported), and verify Northline stock restores without altering Harbor stock.

## Test results

27 backend tests passed (12 Day 6 regression tests + 15 security and tenant tests) using Python 3.12 in the development environment. Six Day 5 frontend regression tests and the TypeScript/Vite production build passed. Chromium integration tests verified invalid login, owner sale, persisted login after reload, employee direct API denial, logout, tenant switching and mobile layout. Windows testing remains your practical exercise.

## Limitations and next steps

No actual payment processing, live AI, password change/reset, registration/invitation, email verification, MFA, login throttling, application audit trail for identity actions, organizational management, centralized session revocation UI, production HTTPS, PostgreSQL row-level security, or independent penetration testing. SQLite tenant separation is application-scoped with composite foreign keys, not database-enforced row-level access policies. There is a small window between per-request authorization and a concurrent account revocation; real deployment needs an explicit authorization-consistency strategy. Session hashes and password hashes remain confidential even though passwords for these demo accounts are public. Do not deploy this demonstration beyond localhost. Independent security review and production controls are mandatory before use with genuine customer data.

## References

- OWASP Password Storage Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP Authorization Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- OWASP CSRF Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html

## Commit after local verification
Stop both servers before running:
```powershell
cd "$HOME\Desktop\bizpilot-ai"
git status
git add README.md backend frontend docs/DAY7_SECURITY.md
git status
git commit -m "Day 7: Add authentication and business access control"
git push
```
Check generated SQLite databases, .venv, node_modules and dist are not staged. Do not commit real credentials.
