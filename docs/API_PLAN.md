# API plan — draft, not implemented

Every endpoint communicates JSON (except session cookies/headers if selected). Authorization is server-side. All data queries use the authenticated tenant; object IDs alone never grant access.

| Method | Endpoint | Role / purpose |
|---|---|---|
| POST | /auth/login | Establish authenticated session |
| GET | /me | User and authorized business memberships |
| GET | /dashboard | Owner-only summarized metrics and date filters |
| GET | /products | Owner: full details; employee: inventory availability and display fields only |
| POST | /products | Owner creates product |
| PATCH | /products/{id} | Owner updates catalog, not stock |
| POST | /inventory/receipts | Owner records incoming stock |
| POST | /inventory/adjustments | Owner records reasoned adjustment |
| GET | /inventory/movements | Owner views ledger |
| GET | /customers | Owner list; minimal role-scoped lookup if draft workflow is enabled |
| POST | /customers | Owner registers customer |
| POST | /orders | Owner and proposed employee draft submission |
| GET | /orders | Owner all business orders; employee own draft status only |
| POST | /orders/{id}/confirm | Owner validates and confirms draft atomically |
| POST | /orders/{id}/fulfill | Owner records shipment or collection |
| POST | /orders/{id}/cancel | Owner cancels unfulfilled order |
| POST | /returns | Owner requests return |
| POST | /returns/{id}/approve | Owner approves eligible return |
| POST | /returns/{id}/receive | Owner records inspection and restocking/credit |
| POST | /ai/chat | Later: owner read-only, tenant-scoped insights |

## Example: order confirmation contract

Request: authenticated owner; draft order ID and unique operation key. Server retrieves catalog/order details, validates quantities, ensures stock is sufficient, snapshots price and cost and records stock reservation and confirmed order in the same transaction. The customer cannot supply an authoritative price or profit amount.

Responses: success (confirmed order with calculated totals); 400 invalid input; 401 unauthenticated; 403 role forbidden; 404 missing or cross-tenant object; 409 insufficient stock, incompatible state or mismatched duplicate operation key. Retries with the same key and payload return the original result rather than reserve stock twice.

Do not expose internal costs/margins or owner-only reports to employees, including through response fields. Return objects without sensitive columns.
