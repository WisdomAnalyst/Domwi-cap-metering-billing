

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
||||
| Free | 1,000             | 100,000           |
| Pro  | 50,000 | 5,000,000 |

## Money representation
- All money is integer **micro-USD** (1 USD = 1,000,000 micro-USD). No floats anywhere.
- Rates are expressed as micro-USD per 1,000,000 tokens, so cost = tokens × rate ÷ 1,000,000.
- Rounding: each usage line is rounded **half-up to the nearest micro-USD** at the end of the
  computation, never per intermediate step.

## Pricing constants (pinned in config/pricing.json) (v1, pinned)
| Category | Rate (micro-USD per 1M tokens) | Notes |
|          |                                |
| Input (fresh) | 500,000 ($0.50) | illustrative |
| Input (cached) | 125,000 ($0.125) | cheaper than fresh input |
| Output | 2,000,000 ($2.00) | |
| Reasoning | billed at output rate | counts as output, not a separate category |
| API call | 1,000 per call ($0.001) | illustrative |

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
| Situation | Code | Reason message example |
|           |      |                        |
| Active plan, quota exhausted | 429 | "API call quota exceeded for this billing period (1000/1000)." |
| Subscription past_due / unpaid / canceled | 402 | "Payment required: subscription is past_due. Update payment to continue." |
| Idempotency key reused, different payload | 422 | "Idempotency key was already used with a different request body." |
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
1. **Stack:** Python 3.12, FastAPI, psycopg 3, Alembic. SQLAlchemy is not used. Raw SQL goes through the repository module only.
2. **Pro plan:** 50,000 API calls and 5,000,000 AI tokens per month. Fixed for v1.
3. **Pricing:** the constants in `config/pricing.json` are fixed for v1. They are illustrative, not real provider prices.
4. **Rounding:** half-up per line item, computed as `(tokens * rate + 500000) // 1000000`. Each category is rounded separately and never summed before pricing.
5. **Status codes:** Free over quota returns 402. Pro over cap returns 429. Both return a JSON body with a clear message.
6. **Background job:** a nightly rollup snapshot that recomputes each tenant's period cost. It retries with backoff (3 attempts) and logs `ALERT: rollup failed for tenant X after 3 attempts` on final failure. The webhook-retry worker is not built.
