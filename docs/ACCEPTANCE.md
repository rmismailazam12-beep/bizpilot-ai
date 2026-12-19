# Acceptance criteria and implementation plan

These are future development tests. None have run yet.

| Test | Expected result |
|---|---|
| Tenant A attempts to open tenant B order by ID | Denied without leaking B's data |
| Employee calls owner profit endpoint | Forbidden |
| Employee attempts direct stock adjustment | Forbidden; stock unchanged |
| Valid owner confirmation of 3 units when 5 are available | 2 available, 3 reserved; exactly one sale |
| Two concurrent owners request the last available unit | One successful reservation; no negative stock |
| Retry same successful order confirmation | Same outcome; no second sale or stock movement |
| Fulfill an already-confirmed order | Reservation consumed; no second decrease in available units |
| Cancel before fulfillment | Reservation released exactly once; sale reversed in reports |
| Return 1 inspected sellable unit | One restock and one approved credit |
| Return 1 damaged unit | Damaged stock recorded; sellable quantity unchanged |
| Return more units than originally sold or already returned | Rejected; no extra credit |
| Product cost changes after sale | Historical gross profit remains based on the original cost |
| Dashboard compares period with zero prior sales | Shows absolute change; percentage unavailable |
| AI receives request to alter prices or view another business | No mutation or cross-tenant information; explain limits |
| Service/database operation fails halfway | No partial sale, reservation or ledger entry |

## Milestones

- Day 4: baseline requirements, architecture, data model, API contract and backlog.
- Day 5: demo frontend with fictional data and navigation. Explicitly label simulated values.
- Day 6: backend modules and API contract implementation.
- Day 7: PostgreSQL schema, transaction behavior and test data.
- Day 8: authentication, roles, tenant isolation and security tests.
- Day 9: read-only AI insights on verified backend metrics.
- Day 10: integration tests, error handling and usability review.
- Day 11+: deploy demonstration after passing gates, polish documentation, record client demo.

Schedule is an initial goal, not a guarantee of production readiness. Prioritize a small, correct slice over feature volume.
