"""initial schema

Revision ID: 9bd1c57a7a10
Revises:
Create Date: 2026-01-01 00:00:00
"""
from typing import Sequence, Union

from alembic import op

revision: str = "9bd1c57a7a10"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UPGRADE_STATEMENTS = [
    """
    CREATE TABLE plans (
      id          BIGSERIAL PRIMARY KEY,
      name        TEXT NOT NULL UNIQUE CHECK (name IN ('Free', 'Pro')),
      quota_units BIGINT NOT NULL CHECK (quota_units >= 0),
      pricing_ref TEXT NOT NULL,
      created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE tenants (
      id          BIGSERIAL PRIMARY KEY,
      slug        TEXT NOT NULL UNIQUE,
      name        TEXT NOT NULL,
      plan_id     BIGINT NOT NULL REFERENCES plans(id),
      created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE subscriptions (
      id                      BIGSERIAL PRIMARY KEY,
      tenant_id               BIGINT NOT NULL REFERENCES tenants(id),
      stripe_customer_id      TEXT,
      stripe_subscription_id  TEXT UNIQUE,
      status                  TEXT NOT NULL,
      created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
      updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE usage_events (
      id               BIGSERIAL PRIMARY KEY,
      tenant_id        BIGINT NOT NULL REFERENCES tenants(id),
      usage_type       TEXT NOT NULL CHECK (usage_type IN ('api_calls', 'ai_tokens')),
      quantity         BIGINT NOT NULL CHECK (quantity > 0),
      cost_micros      BIGINT NOT NULL CHECK (cost_micros >= 0),
      idempotency_key  TEXT NOT NULL,
      response_status  INTEGER,
      response_body    JSONB,
      created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
      CONSTRAINT usage_events_tenant_key_uq UNIQUE (tenant_id, idempotency_key)
    )
    """,
    """
    CREATE INDEX usage_events_tenant_created_idx
      ON usage_events (tenant_id, created_at)
    """,
    """
    CREATE TABLE processed_stripe_events (
      stripe_event_id  TEXT PRIMARY KEY,
      event_type       TEXT NOT NULL,
      processed_at     TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
]

DOWNGRADE_STATEMENTS = [
    "DROP TABLE IF EXISTS processed_stripe_events",
    "DROP TABLE IF EXISTS usage_events",
    "DROP TABLE IF EXISTS subscriptions",
    "DROP TABLE IF EXISTS tenants",
    "DROP TABLE IF EXISTS plans",
]


def upgrade() -> None:
    for stmt in UPGRADE_STATEMENTS:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in DOWNGRADE_STATEMENTS:
        op.execute(stmt)