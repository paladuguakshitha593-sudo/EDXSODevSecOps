# Blameless Incident Postmortem — Frontend API Misconfiguration & Unrefunded Credits (Fictional)

## 1. Summary
On a Friday morning, a manual frontend deployment pointed the production web app to `http://localhost:8000/api` instead of the production API gateway. As a result, 312 video generation requests failed between 10:20 and 14:10 IST, while user credits were still deducted without refund.

## 2. Impact
- **Duration:** 3 hours 50 minutes (10:20 – 14:10 IST)
- **User Impact:** 312 failed video generation attempts; affected users lost paid credits.
- **Detection:** Reported by a customer via WhatsApp at 12:40 IST (2 hours 20 minutes after impact began).

## 3. Root Cause
1. Manual deployment without automated environment/config validation allowed a local development URL (`http://localhost:8000/api`) to ship to production.
2. Synchronous credit deduction occurred before confirming job creation/completion.

## 4. Detection Gap
- No alert existed for sudden drops in `video_jobs_queued_total` or spikes in frontend/API connection failures.

## 5. Timeline (IST)
- **10:05** — New frontend version deployed manually.
- **10:20** — Sign-ups continue, but every Generate Video click fails; credits still deducted.
- **12:40** — First customer complaint arrives via WhatsApp.
- **13:30** — Developer identifies production frontend calling `http://localhost:8000/api`.
- **14:10** — Old frontend version restored manually. 312 generations failed.

## 6. Corrective Actions
| Priority | Action | Owner |
|---|---|---|
| P0 | Reconcile and refund credits for all 312 failed generations | Backend / Finance Ops |
| P0 | Add `VideoGenerationDropDetected` Prometheus alert (triggers within 5 min) | DevOps |
| P1 | Replace manual deploys with CI/CD pipeline + config validation | Platform / DevOps |
| P1 | Implement reserve-then-deduct-on-success credit ledger | Backend |
| P2 | Add synthetic end-to-end smoke test after every deploy | QA / DevOps |

## 7. Credit Reconciliation Plan
1. Query `video_jobs` / `credit_ledger` for all jobs between `10:05` and `14:10 IST` with `status != 'completed'` and `credits_settled == 0`.
2. Execute an idempotent refund transaction: increment `users.credits_balance`, set `credits_settled = -1`, and insert a `refund` row in `credit_ledger`.
3. Notify affected users with their updated credit balance.
