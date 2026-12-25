import os

import psycopg
from dotenv import load_dotenv
from psycopg.types.json import Jsonb

load_dotenv(override=True)


def connect() -> psycopg.Connection:
    url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")
    return psycopg.connect(url)


def find_tenant_id(conn, slug: str) -> int | None:
    row = conn.execute("SELECT id FROM tenants WHERE slug = %s", (slug,)).fetchone()
    return row[0] if row else None


def insert_usage_event(conn, *, tenant_id, counters: dict, cost_micros: int,
                       idempotency_key: str, request_hash: str,
                       status: int, snapshot: dict):
    """Insert one row per request.

    Returns the stored snapshot if this call created the row, or None if the
    (tenant_id, idempotency_key) pair already exists.
    """
    row = conn.execute(
        """
        INSERT INTO usage_events
            (tenant_id, api_calls, input_tokens, cached_input_tokens,
             output_tokens, reasoning_tokens, cost_micros,
             idempotency_key, request_hash, response_status, response_snapshot)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
        RETURNING response_snapshot
        """,
        (tenant_id, counters["api_calls"], counters["input_tokens"],
         counters["cached_input_tokens"], counters["output_tokens"],
         counters["reasoning_tokens"], cost_micros,
         idempotency_key, request_hash, status, Jsonb(snapshot)),
    ).fetchone()
    return row[0] if row else None


def find_stored_request(conn, tenant_id, idempotency_key):
    """Returns (response_status, response_snapshot, request_hash) or None."""
    return conn.execute(
        """
        SELECT response_status, response_snapshot, request_hash
        FROM usage_events
        WHERE tenant_id = %s AND idempotency_key = %s
        """,
        (tenant_id, idempotency_key),
    ).fetchone()