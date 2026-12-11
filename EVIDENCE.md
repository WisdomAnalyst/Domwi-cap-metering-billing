# EVIDENCE

One proof per requirement. Format each entry as: test name + output, a curl transcript, or a log line.
Claims without evidence count as not done.

## Metering
- [ ] Exactly one usage event under retries (idempotency key)
  - Proof:

## Quotas
- [ ] Requests over limit rejected with correct 429/402 and a reason message
  - Proof:
- [ ] Boundary behavior (N-1, N, N+1, straddling request) matches documented rule
  - Proof:

## Cost calculation
- [ ] Integer money math; no floats in money fields
  - Proof:
- [ ] Cached-input and reasoning-token totals match hand-computed values
  - Hand computation (worked by hand before coding):
  - Proof:
- [ ] GET /usage cost matches pinned pricing constants
  - Proof:

## Stripe integration
- [ ] Test Checkout flips tenant Free → Pro via webhook
  - Proof:
- [ ] Bad-signature webhook → 400, no DB writes
  - Proof:
- [ ] Replayed event processed exactly once
  - Proof:

## Data model, tests, docs
- [ ] Tenants, plans, subscriptions, usage events; tenant data isolated
  - Proof:
- [ ] README, diagram, setup steps; required files present
  - Proof: