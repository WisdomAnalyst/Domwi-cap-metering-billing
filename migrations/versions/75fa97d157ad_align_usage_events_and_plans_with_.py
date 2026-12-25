"""align usage_events and plans with DESIGN.md

Revision ID: 75fa97d157ad
Revises: 8c8165f8d7f8
Create Date: 2026-12-25 00:00:00

"""
from typing import Sequence, Union

from alembic import op

revision: str = "75fa97d157ad"
down_revision: Union[str, None] = "8c8165f8d7f8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None




def upgrade() -> None:
    # Dev data from the Stage 2 contract is not migrated. Clear it so NOT NULL columns can be added.
    op.execute("DELETE FROM usage_events")

    # plans: match DESIGN.md
    op.execute("ALTER TABLE plans RENAME COLUMN quota_units TO api_call_limit")
    op.execute("ALTER TABLE plans ADD COLUMN token_limit BIGINT NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE plans ADD CONSTRAINT plans_token_limit_check CHECK (token_limit >= 0)")
    op.execute("UPDATE plans SET api_call_limit = 1000,  token_limit = 100000  WHERE name = 'Free'")
    op.execute("UPDATE plans SET api_call_limit = 50000, token_limit = 5000000 WHERE name = 'Pro'")

    # usage_events: one row per request, one column per counter
    op.execute("ALTER TABLE usage_events DROP CONSTRAINT IF EXISTS usage_events_usage_type_check")
    op.execute("ALTER TABLE usage_events DROP CONSTRAINT IF EXISTS usage_events_quantity_check")
    op.execute("ALTER TABLE usage_events DROP COLUMN IF EXISTS usage_type")
    op.execute("ALTER TABLE usage_events DROP COLUMN IF EXISTS quantity")
    op.execute("ALTER TABLE usage_events RENAME COLUMN response_body TO response_snapshot")

    for col in ["api_calls", "input_tokens", "cached_input_tokens",
                "output_tokens", "reasoning_tokens"]:
        op.execute(f"ALTER TABLE usage_events ADD COLUMN {col} BIGINT NOT NULL DEFAULT 0")
        op.execute(
            f"ALTER TABLE usage_events ADD CONSTRAINT usage_events_{col}_check CHECK ({col} >= 0)"
        )

    op.execute("ALTER TABLE usage_events ADD COLUMN request_hash TEXT NOT NULL")
    op.execute("ALTER TABLE usage_events ALTER COLUMN created_at SET DEFAULT now()")


def downgrade() -> None:
    # Dev-only migration. Reverting would require restoring the Stage 2 schema,
    # so reset the database instead of downgrading.
    raise NotImplementedError("Dev-only migration: reset the database instead of downgrading.")
