# Day 5 — Interactive frontend prototype

## Purpose

Demonstrate the Day 4 requirements in a working owner-facing interface before implementing the backend. All records belong to a fictional clothing business, Northline Outfitters; amounts are in USD and the fixed demo date is December 18, 2026. The interface includes overview, inventory, orders, customers, reports, and rule-based insights.

## Run locally (Windows PowerShell)

Extract the supplied ZIP into your existing `bizpilot-ai` repository. If a `frontend` folder already exists, back it up outside the repository before extracting the replacement. Keep the existing README and Day 4 documentation.

```powershell
cd "$HOME\Desktop\bizpilot-ai\frontend"
npm ci
npm test
npm run build
npm run dev
```

Open the local URL shown by Vite (normally `http://127.0.0.1:5173/`) in a browser. Stop the dev server with Ctrl+C when finished. Use a compatible Node.js version; the project was built and tested with Node 24.24.0. The project uses React, TypeScript, Vite, Tailwind CSS and Lucide icons.

## What to explore

- Change the date range and compare current versus previous net sales.
- Open Inventory, search for Linen, and filter to out-of-stock items.
- Open Orders, filter by Returned, and inspect fictional records.
- Open Customers, find a fictional customer, and view completed order spending.
- Open Reports and export a CSV for the selected period.
- Open Insights to see deterministic business suggestions, not calls to an AI model.

## Logic and limitations

- `src/data.ts`: deterministic sample products, customers, orders, monetary calculations and date comparisons. Values use integer cents.
- `src/App.tsx`: components, navigation, filters, chart, CSV export and insight views.
- `src/styles.css`: responsive styling, with Tailwind CSS available.
- `tests/data.test.ts`: automated data and calculation checks.
- Net sales sum completed orders after discounts; gross profit subtracts their product costs. No tax, shipping, operating expenses or net profit calculations. Returned orders are modeled as fully refunded on the original order date; real accounting needs separate dated sale and return events.
- Inventory is a fixed current stock snapshot, not historical stock computed from order records. Employees cannot edit records because the entire demo is read-only, not because real authorization exists.
- There is no server, real AI, authentication, tenant isolation, database, payment processing or stock mutation. Do not enter real customer or confidential information. The Day 4 architecture is a plan for future development.

## Validation

Production TypeScript/Vite build passed; all six automated tests passed. Chromium browser checks passed for navigation, date-range changes, inventory filtering/search, order filtering, customer search, CSV download, insights and responsive mobile navigation. Testing was conducted in the development environment; verify again on your Windows machine.

## Commit after local verification

```powershell
cd "$HOME\Desktop\bizpilot-ai"
git status
git add frontend docs/DAY5_FRONTEND.md
git commit -m "Day 5: Build interactive business dashboard prototype"
git push
```

Your root `.gitignore` excludes dependency and build folders. Verify that no `node_modules`, `dist`, or sensitive files were staged before committing.
