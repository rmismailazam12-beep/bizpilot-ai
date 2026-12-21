# Day 9 — PostgreSQL migration and database architecture

**Complexity: 8/10.** Local fictional-data teaching prototype. No application code typing required.

## Why migrate?

SQLite is a database file and is useful for local and smaller applications. PostgreSQL is a separate server that supports concurrent clients, row locks, robust transaction isolation and database-level row policies. PostgreSQL is not automatically production-ready or faster for every workload.

### What changed
- Both storage engines work; SQLite remains the default until explicitly configured.
- A new, dedicated PostgreSQL database is created on request. The migration takes a read-only SQLite backup and verifies every transferred row and column. It rejects a nonempty target (no destructive overwrite), and commits schema/data together. Old browser sessions are not copied: log in again. All other known business and account records, including operation keys, are copied.
- Money is integral cents. Historical costs/discounts and stock movement records are preserved. All application reports and the Day 8 assistant work on both engines.
- Each sale/return obtains a per-business row lock **before** checking operation-key replay and allocating order sequence numbers. The same stock cannot be sold twice. A failed transaction rolls back all its changes. Reports use a consistent, read-only repeatable-read PostgreSQL transaction.
- Forced row-level security (RLS) on customers, products, orders, operations and stock movements. The tenant is set for each transaction using the authenticated account (never selected by a request body). Missing tenant context produces no rows. Explicit tenant predicates and composite foreign keys remain in place.
- Health endpoint reports the active storage engine. No silent fallback to SQLite if PostgreSQL is down.

## Step 1 — Update the existing project

Stop both development servers (Ctrl+C). Run `git status` at the existing project root and ensure your Day 8 work is committed; preserve any custom uncommitted edits. Extract the Day 9 ZIP and merge its contents into Desktop/bizpilot-ai, replacing matching project source files. Do not remove the existing repository, .venv, or backend/data.

## Step 2 — Regression tests (SQLite)

In PowerShell:

```powershell
cd "$HOME\Desktop\bizpilot-ai\backend"
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Expected: 37 existing tests pass and eight optional PostgreSQL tests are skipped (45 discovered, OK (skipped=8)). The Starlette/httpx warning may remain; it is not a failing test. PostgreSQL is not required for this first check.

## Step 3 — Install PostgreSQL for Windows

Use https://www.postgresql.org/download/windows/ and the EDB installer link. Select a supported **PostgreSQL 18.x Windows x86-64** release. Keep PostgreSQL Server, pgAdmin 4, and Command Line Tools selected. Default folders and port 5432 are suitable for this tutorial. Set a strong private password for the installer account `postgres`; write it down securely. Leave locale at default. Skip Stack Builder if prompted.

Verify the PostgreSQL Windows service is running; if port 5432 is already in use, do not stop unknown services or blindly overwrite an existing instance. Ask for help first.

## Step 4 — Migrate your existing local data

Keep the SQLite server stopped. Do not make new sales on SQLite after the migration starts.

In your backend terminal, set explicit local environment settings:

```powershell
cd "$HOME\Desktop\bizpilot-ai\backend"
$env:PGHOST = "127.0.0.1"
$env:PGPORT = "5432"
$env:PGDATABASE = "bizpilot"
$env:PGUSER = "bizpilot_app"
.\.venv\Scripts\python.exe -m app.migrate_postgres --create-local
```

The script asks for the installer postgres password and a NEW separate app password (minimum 12 characters, confirmation required). Type them when prompted; characters may not be shown. Do not screenshot or share these passwords. This creates a new database and non-superuser role, and copies the Day 7/8 database from backend/data/bizpilot_day7.sqlite3. Output lists a backup filename, verified counts, and "Migration verified. PostgreSQL is ready."

If the role or database exists already the setup refuses to overwrite it; ask for help or use existing credentials with the migration command **without** `--create-local`, only if that target is a dedicated empty database. Never run destructive SQL to resolve this. A failed setup can leave a newly created empty database or role; the original SQLite file and its backup are not deleted. If the source is not found, locate your existing SQLite file (don't seed a blank replacement for data you want to migrate) and use `--source` with its full path. Database driver errors are deliberately generic to avoid exposing private data.

## Step 5 — Start on PostgreSQL

Use the same backend terminal; the app password entered into the migration script is not retained in the shell.

```powershell
$env:PGPASSWORD = [System.Net.NetworkCredential]::new("", (Read-Host "bizpilot_app password" -AsSecureString)).Password
$env:BIZPILOT_DATABASE = "postgresql"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/api/health. Expected JSON:

```json
{"status":"ok","mode":"local-demo","database":"postgresql"}
```

In a separate terminal:

```powershell
cd "$HOME\Desktop\bizpilot-ai\frontend"
npm test
npm run build
npm run dev
```

Open http://127.0.0.1:5173. Sign in again using the existing demo accounts. Compare your dashboard and assistant totals with the figures before migration. Harbor and Northline must remain separate; employee access stays restricted. Use fictional demo transactions only.

When restarting from a new PowerShell terminal, set the environment variables in Steps 4 (not the migration command) and 5 again. Never put credentials in the code, screenshots, Git commits or client JavaScript.

## Step 6 — Real PostgreSQL integration tests

Optional but recommended before publishing. The tests require the local installer admin password to create/delete **disposable random test databases and a test-only role**. They do not use or reset the live bizpilot database. Stop the backend server first for a simpler local test session.

```powershell
cd "$HOME\Desktop\bizpilot-ai\backend"
$env:PGPORT = "5432"
$env:PGTEST_ADMIN_PASSWORD = [System.Net.NetworkCredential]::new("", (Read-Host "postgres installer password" -AsSecureString)).Password
$env:BIZPILOT_PG_TEST = "1"
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_postgres.py -v
Remove-Item Env:PGTEST_ADMIN_PASSWORD -ErrorAction SilentlyContinue
Remove-Item Env:BIZPILOT_PG_TEST -ErrorAction SilentlyContinue
```

Expected: 8 tests, OK. Coverage: migration fidelity and SQLite backup; refusal to overwrite a nonempty target; RLS fail-closed reads and blocked cross-tenant writes; live API/employee permissions; concurrent sales; duplicate request replay and tenant-local keys; concurrent returns; rollback/inventory movement reconciliation.

Development verification used a real local PostgreSQL 18.7 instance with temporary fictional-data databases. 37 existing SQLite tests, eight PostgreSQL tests, and six frontend tests have been exercised. The Windows installer and the user's personal migration are not run from this workspace.

## Step 7 — PostgreSQL backup and restore drill (after successful migration)

The migration already makes a SQLite backup. PostgreSQL needs new ongoing backups after switching. Use the installed PostgreSQL 18 command-line tools. Make backups as the local administrator for this exercise because forced RLS on business tables would prevent the app role from dumping all rows. Keep the dump in backend/data (ignored by Git) and private: it contains demo customer records, password hashes and session hashes.

In a new PowerShell terminal, with the correct installed folder (adjust version/path if different):

```powershell
cd "$HOME\Desktop\bizpilot-ai\backend"
$pgbin = "$env:ProgramFiles\PostgreSQL\18\bin"
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$backup = "$PWD\data\bizpilot-backup-$stamp.dump"
& "$pgbin\pg_dump.exe" -h 127.0.0.1 -p 5432 -U postgres -Fc -d bizpilot -f "$backup"
if ($LASTEXITCODE -ne 0) { throw "Backup failed; stop here." }
```

Enter the postgres installer password privately when prompted. If an existing PGPASSWORD environment variable holds the *app* password, remove it first with `Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue` in this terminal only.

Restore only to a NEW uniquely named database, never overwrite the active one:

```powershell
$restoreName = "bizpilot_restore_$stamp"
& "$pgbin\createdb.exe" -h 127.0.0.1 -p 5432 -U postgres -O bizpilot_app "$restoreName"
if ($LASTEXITCODE -ne 0) { throw "Could not create fresh restore database." }
& "$pgbin\pg_restore.exe" -h 127.0.0.1 -p 5432 -U postgres --exit-on-error --single-transaction -d "$restoreName" "$backup"
if ($LASTEXITCODE -ne 0) { throw "Restore failed. Do not use this database." }
& "$pgbin\psql.exe" -h 127.0.0.1 -p 5432 -U postgres -d "$restoreName" -c "DELETE FROM sessions;"
if ($LASTEXITCODE -ne 0) { throw "Could not invalidate restored sessions." }
```

Verify the restored copy by temporarily setting PGDATABASE to its name and starting the backend **instead of** the main instance; compare reports read-only. Stop the restored instance and set PGDATABASE back to bizpilot before recording sales. Restore passwords/user roles are preserved only if the corresponding PostgreSQL role exists, which it does for this same-server exercise. Do not start both instances with live writes. The pg_dump/pg_restore commands are documented from official tools; the embedded test server did not include those utilities, so these commands require validation on your Windows installation.

## Commit after testing

```powershell
cd "$HOME\Desktop\bizpilot-ai"
git add README.md backend frontend docs/DAY9_DATABASE.md
git status
git commit -m "Day 9: Add PostgreSQL migration and tenant row security"
git push
```

Verify that no database, backup, password, or actual private data is staged.

## Fallback and limitations

Before PostgreSQL has accepted new writes, you can stop it and revert to SQLite by setting `$env:BIZPILOT_DATABASE = "sqlite"` and restarting FastAPI. After PostgreSQL accepts new sales, switching to SQLite would show only its old snapshot. There is no automatic reverse migration, replication, or dual-writing; don't use SQLite as an automatic outage fallback for a running business.

The PostgreSQL application role owns the demo tables. FORCE RLS protects the fixed queries against accidental missing filters but the table owner could change policies, and a compromised backend can set a different tenant. Real deployments need separate migration/runtime roles, role restrictions, connection pooling, indexes based on measured workloads, TLS, secrets management, backups tested on a separate server, and independent security review. User/account/session/business metadata tables are not protected by tenant RLS; their access is controlled by fixed backend auth logic. The app role never needs to be a database superuser. No high-availability failover, real payment processing or production security certification is included.

## Official documentation
- https://www.postgresql.org/download/windows/
- https://www.postgresql.org/docs/18/transaction-iso.html
- https://www.postgresql.org/docs/18/ddl-rowsecurity.html
- https://www.postgresql.org/docs/18/app-pgdump.html
- https://www.postgresql.org/docs/18/app-pgrestore.html
