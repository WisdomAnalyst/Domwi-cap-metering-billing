

# Design: Usage Metering & Billing Engine

## Problem
SaaS tenants consume billable actions (API calls, AI tokens). The system must record each
action exactly once, enforce plan quotas, compute cost in exact integer math, and keep
plan state in sync with Stripe via verified webhooks.

## Non-goals
- No live Stripe mode, ever. Test mode and test cards only.
- No proration, invoicing, or overage billing in the core. (Stretch goals only.)
- No real payments. Stripe test mode only.
- No live model calls. Token counts are simulated input.

## Plans and quotas 
| Plan | API calls / month | AI tokens / month |
|------|-------------------:|------------------:|
| Free | 1000               | 100000            |
| Pro  | 50000              | 5000000           |

## Money representation
- All money is integer **micro-USD** (1 USD = 1,000,000 micro-USD). No floats anywhere.
- Rates are expressed as micro-USD per 1,000,000 tokens, so cost = tokens × rate ÷ 1,000,000.
- Rounding: each usage line is rounded **half-up to the nearest micro-USD** at the end of the
  computation, never per intermediate step.

## Pricing constants (v1, pinned in config/pricing.json)
| Category       | Rate (micro-USD per 1M tokens) | Notes                                |
|----------------|-------------------------------:|--------------------------------------|
| Input (fresh)  | 500000 ($0.50)                 | illustrative                         |
| Input (cached) | 125000 ($0.125)                | cheaper than fresh input             |
| Output         | 2000000 ($2.00)                | reasoning tokens are billed here too |
| API call       | 1000 per call ($0.001)         | illustrative                         |

Key rule: the four token categories are **never summed into one number before pricing**.
Each is priced at its own rate.

## Data model
- `tenants(id, name, plan_id, status, created_at)`
- `plans(id, name, api_call_limit, token_limit)`
- `subscriptions(id, tenant_id, stripe_subscription_id UNIQUE, stripe_customer_id, status, current_period_end)`
- `usage_events(id, tenant_id, type, quantity, idempotency_key, request_hash, response_snapshot, created_at, UNIQUE(tenant_id, idempotency_key))`
- `processed_webhook_events(stripe_event_id PRIMARY KEY, type, processed_at)`
- Indexes: `usage_events(tenant_id, type, created_at)` for monthly rollups.

## Metering API contract
`POST /generate` with headers `Idempotency-Key: <uuid>` and body
`{ "tenant_id", "api_calls": int, "input_tokens": int, "cached_input_tokens": int, "output_tokens": int, "reasoning_tokens": int }`

Idempotency behavior:
1. Compute `request_hash` over the canonical body.
2. Inside one transaction, insert the usage event. A unique-constraint conflict means the key
   already exists.
3. Same key + same hash → return the stored `response_snapshot`. No new event.
4. Same key + different hash → **422** (key reused with a different payload).

## Quota rule (exact) 
- Let `used` = sum of this tenant's usage for the current period for the requested type.
- Let `requested` = the amount in this request.
- **Allowed iff `used + requested ≤ limit`.** A request that would cross the limit is rejected
  whole, with no partial recording.
- Consequence: at `used = 999, limit = 1000`, a request of 1 passes (`used` becomes 1000); a
  request of 2 is rejected.

Concurrency: the quota check and insert run in one transaction, with `SELECT ... FOR UPDATE`
on the tenant row. Two concurrent requests cannot both pass the check.

## Status-code semantics  
| Situation | Code | Message example |
|-----------|-----:|-----------------|
| Free tenant, usage + requested > limit | 402 | "Upgrade required: Free plan limit reached (1000/1000 API calls)." |
| Pro tenant, usage + requested > limit | 429 | "Quota exceeded: Pro plan limit reached (50000/50000 API calls)." |
| Subscription past_due / unpaid / canceled | 402 | "Payment required: subscription is past_due. Update payment to continue." |
| Idempotency key reused with a different body | 422 | "Idempotency key was already used with a different request body." |
| Bad input | 400 | Field-level validation errors |

## Stripe integration
- `POST /billing/checkout` creates a Checkout Session in test mode for the Pro price.
- `POST /webhooks/stripe` uses the **raw body** for signature verification (`whsec_` secret).
  - Bad signature → 400, no writes.
  - Valid event: in **one transaction**, insert into `processed_webhook_events` (unique
    `stripe_event_id`) and apply the event's current subscription state. A duplicate event
    hits the unique constraint and is ignored.
- Plan sync: subscription status and plan are derived from the event object's current state,
  not from assumed event order.

## Background job 
Choice: a **nightly usage snapshot** job that writes per-tenant monthly totals, with retries and
a failure log line. (Alternative: a webhook-retry worker.)

## Layers
Routes (HTTP) → Services (MeterService, QuotaService, PricingService, BillingService) →
Repositories (Postgres) · Stripe adapter · Pricing config.

## Decisions (final)
1. **Stack:** Python 3.12, FastAPI, psycopg 3, Alembic. SQLAlchemy is installed only as an Alembic dependency. All queries are raw SQL through the repository module (psycopg 3).
2. **Pro plan:** 50,000 API calls and 5,000,000 AI tokens per month. Fixed for v1.
3. **Pricing:** the constants in `config/pricing.json` are fixed for v1. They are illustrative, not real provider prices.
4. **Rounding:** half-up per line item, computed as `(tokens * rate + 500000) // 1000000`. Each category is rounded separately and never summed before pricing.
5. **Status codes:** Free over quota returns 402. Pro over cap returns 429. Both return a JSON body with a clear message.
6. **Background job:** a nightly rollup snapshot that recomputes each tenant's period cost. It retries with backoff (3 attempts) and logs `ALERT: rollup failed for tenant X after 3 attempts` on final failure. The webhook-retry worker is not built.

## Stage 2: Metering and idempotency

- **Transport:** `Idempotency-Key` header. Uniqueness is enforced by
  `UNIQUE (tenant_id, idempotency_key)` on `usage_events`, so keys are scoped per tenant.
- **Tenant identification:** `X-Tenant` header carrying the tenant slug.
  Unknown slugs return 404. Missing or malformed headers return 400.
- **Success status:** the first successful request returns 201 with the recorded body.
- **Replay:** a duplicate key returns the stored status and body. No row is inserted.
- **Concurrency:** `INSERT ... ON CONFLICT DO NOTHING ... RETURNING response_body`
  is the guard. Parallel duplicates are resolved by the database, not application checks.
- **Same key, different body:** the first response is replayed. Known limitation.
  A `request_hash` column and a 422 response are deferred to a stretch item.
- **Validation:** body errors return 400 (not Pydantic's default 422).
- **Cost:** `cost_micros` is 0 in Stage 2. Stage 3 replaces it with pinned pricing.