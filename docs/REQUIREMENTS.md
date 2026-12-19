# Product requirements — Day 4

## Scenario and objective

A small clothing retailer with five employees needs a centralized view of sales, margins, returns and stock. The target audience is international small retailers. Initial release uses fictional sample data and one location per business.

## User's decisions

1. Owners need stock remaining, earnings/revenue, profit, returns and sales growth or decline immediately after login.
2. Employees must not manually alter stock counts, prices, official sales or profit records.
3. Stock is updated for purchases and returns.
4. Dedicated servers per company were suggested for data isolation.
5. AI should support revenue opportunities, profit/loss analysis and sales tracking.

## Proposed engineering decisions to validate

- Use a shared application and a tenant-isolated PostgreSQL database for the prototype rather than a server per customer. Verify business separation at application and database layers. Dedicated deployment may be considered later.
- A business has an owner and employees. An employee may view stock availability and optionally submit a draft order, but only an authorized owner can confirm the sale or approve a stock change.
- Count stock movements only once per completed action. Returns increase sellable stock only after receipt and inspection; damaged goods use a separate unavailable state. No direct stock-count editing.
- One currency per business, one stock location, no tax calculation or foreign exchange in the MVP. Store amounts in integer minor units with currency code. Do not present currency-summed data across companies.
- No real payments, refunds to a bank or tax filings. Confirming an order records an internal sale, not a payment-provider charge.
- Net sales = completed merchandise sale amounts less recorded discounts and approved credited returns. Exclude taxes from prototype sales metrics. Gross profit = net sales minus historical cost of goods sold, with appropriate cost reversal for resellable returned goods. Damaged stock is recorded separately for later expense/loss treatment. Do not label this net profit; expense tracking is a later feature.
- Owner can choose a date range. Trend compares the equal-length preceding period in the business time zone. If prior sales are zero, show absolute change and no percentage.

## MVP functional requirements

| ID | Requirement |
|---|---|
| R01 | Business-specific login, owner/employee membership and role enforcement. |
| R02 | Owner dashboard displays available units, low stock, net sales, gross profit, return count and sales trend. |
| R03 | Owner creates products, updates catalog price, receives stock and records authorized adjustments. |
| R04 | Employee can view availability and optionally create drafts; owner confirms or rejects. |
| R05 | Confirmation validates quantity and stock, snapshots price and cost, and atomically records inventory and sale. |
| R06 | Authorized cancellation or return validates order state, quantity and previous returns; never restock damaged goods as available. |
| R07 | Record user, business, timestamp, action and correlation ID in audit history. |
| R08 | AI phase: return read-only sales and product insights grounded in authenticated, tenant-scoped metrics. No mutation tools. |

## Out of scope for prototype

Real card processing, payroll, accounting compliance, full expense ledger, multiple warehouses, marketplace integrations and enterprise customer-specific infrastructure.
