import os

import psycopg
from psycopg.types.json import Jsonb
from dotenv import load_dotenv

load_dotenv(override=True)


def connect() -> psycopg.Connection:
    url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")
    return psycopg.connect(url)


def find_tenant_id(conn, slug: str) -> int | None:
    row = conn.execute("SELECT id FROM tenants WHERE slug = %s", (slug,)).fetchone()
    return row[0] if row else None


def insert_usage_event(conn, *, tenant_id, usage_type, quantity, cost_micros,
                       idempotency_key, status, body):
    """Returns the stored response body if this call created the row, else None."""
    row = conn.execute(
        """
        INSERT INTO usage_events
            (tenant_id, usage_type, quantity, cost_micros,
             idempotency_key, response_status, response_body)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (tenant_id, idempotency_key) DO NOTHING
        RETURNING response_body
        """,
        (tenant_id, usage_type, quantity, cost_micros,
         idempotency_key, status, Jsonb(body)),
    ).fetchone()
    return row[0] if row else None


def find_stored_response(conn, tenant_id, idempotency_key):
    return conn.execute(
        """
        SELECT response_status, response_body
        FROM usage_events
        WHERE tenant_id = %s AND idempotency_key = %s
        """,
        (tenant_id, idempotency_key),
    ).fetchone()