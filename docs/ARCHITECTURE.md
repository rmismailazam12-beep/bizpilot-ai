# Architecture and conceptual database

## Proposed component flow

```mermaid
flowchart TD
  U[Owner or employee] --> UI[React dashboard]
  UI --> API[FastAPI backend]
  API --> AUTH[Authenticated session and tenant authorization]
  AUTH --> MOD[Business logic: inventory, orders, reporting]
  MOD --> DB[(PostgreSQL)]
  MOD --> AI[Restricted read-only AI insights - later]
```

Start as a modular monolith (one backend deployment with clearly separated modules). Avoid microservices until there is a measurable need.

## Data model

```mermaid
erDiagram
  BUSINESS ||--o{ MEMBERSHIP : has
  USER ||--o{ MEMBERSHIP : joins
  BUSINESS ||--o{ PRODUCT : owns
  BUSINESS ||--o{ CUSTOMER : owns
  BUSINESS ||--o{ SALES_ORDER : owns
  CUSTOMER o|--o{ SALES_ORDER : places
  SALES_ORDER ||--|{ ORDER_ITEM : contains
  PRODUCT ||--o{ ORDER_ITEM : references
  PRODUCT ||--o{ STOCK_MOVEMENT : tracks
  BUSINESS ||--o{ AUDIT_EVENT : records
  SALES_ORDER ||--o{ RETURN_REQUEST : has
  RETURN_REQUEST ||--|{ RETURN_ITEM : contains
  ORDER_ITEM ||--o{ RETURN_ITEM : references
```

| Entity | Key fields and meaning |
|---|---|
| Business | id, name, currency, time_zone |
| User | id, verified_identity, password_hash (if local authentication) |
| Membership | business_id, user_id, role, active; unique business/user |
| Product | business_id, id, sku, name, price_minor, current_unit_cost_minor, stock_threshold, active; unique SKU per business |
| Customer | business_id, id, display_name, minimal contact details |
| Sales Order | business_id, id, customer_id (nullable), state, currency, created_by, confirmed_at, discount_minor |
| Order Item | business_id, order_id, product_id, quantity, unit_price_minor, historical_cost_minor, allocated_discount_minor |
| Stock Movement | business_id, product_id, id, quantity_delta, inventory_state, reason, reference_id, performed_by, timestamp, idempotency_key |
| Return Request | business_id, order_id, state, requested_by, approved_by, received_at |
| Return Item | business_id, return_id, order_item_id, quantity, credit_minor, disposition, original_cost_minor |
| Audit Event | business_id, actor_id, entity_type, entity_id, action, timestamp, correlation_id |

This is a conceptual schema, not a deployed migration. In the physical schema all tenant-owned relationships must use tenant-qualified keys (e.g. business_id plus entity_id) to reject cross-business associations.

## Isolation and security

- Verify session identity, then resolve active membership server-side. A browser-provided business ID is a selection hint, not authorization.
- Scope each query and mutation to the verified business. PostgreSQL row-level policies provide defense in depth; run application queries using a non-owner role without policy bypass, and safely set/reset request-specific tenant context.
- Deny unauthorized money and inventory mutations. Store passwords as secure hashes or use trusted authentication; never store raw passwords.
- Use atomic transactions and inventory row locking/conditional updates for sale confirmation. A repeated idempotency key must not create a second sale or stock movement.
- Treat audit history as append-only for application users. Keep sensitive credentials and raw personal data out of logs.
- Never expose arbitrary SQL or write tools to the AI. The AI receives minimal tenant-scoped metrics and explanatory context.

## State decisions

Order: DRAFT -> CONFIRMED -> FULFILLED. Draft orders consume no stock. Confirm decreases available inventory and reserves physical units for fulfillment; fulfillment consumes the reservation without another deduction of available inventory. An authorized cancellation before fulfillment releases reserved units once. Returns after fulfillment use a separate REQUESTED -> APPROVED -> RECEIVED -> CLOSED workflow. Only received, inspected sellable items are restocked. Partial returns are limited to the remaining returnable quantity.

For the MVP track sellable, reserved and damaged units as distinct inventory states; their balances derive from movements or a transactionally maintained summary. Confirmed records and historical unit costs are immutable; corrections are explicit reversing entries, not hidden edits.
