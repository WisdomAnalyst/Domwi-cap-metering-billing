## Pricing constants (pinned in config/pricing.json, version v1)

All money is integer micro-units (1 micro = 0.000001 USD). Never store or compute floats.

| Key | Rate | Micros per unit |
|---|---|---|
| `api_call` | per call | 2000 |
| `input_uncached` | per token | 2 ($2 / 1M tokens) |
| `input_cached` | per token | 1 ($1 / 1M tokens) |
| `output` | per token, includes reasoning | 8 ($8 / 1M tokens) |

Reasoning tokens are a subset of output tokens. They are billed at the output rate and are never added on top of output tokens.

Quota units: `api_call` consumes 1 unit per call. `ai_tokens` consumes 1 unit per token (uncached + cached + output, with reasoning already inside output).

Cost formula for an AI request:
cost_micros = uncached × 2 + cached × 1 + output × 8

Because each term is an independent product summed together, the total does not depend on the order the terms are applied.