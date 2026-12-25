import os

import psycopg
from dotenv import load_dotenv

load_dotenv(override=True)

# Pinned values. Copy quota_units and pricing_ref exactly from DESIGN.md.
PLANS = [
    ("Free", 1000, "pricing_v1"),     # placeholder quota: replace with DESIGN.md value
    ("Pro", 100000, "pricing_v1"),    # placeholder quota: replace with DESIGN.md value
]

TENANTS = [
    ("acme-analytics", "Acme Analytics", "Free"),
    ("beta-labs", "Beta Labs", "Pro"),
]


def main() -> None:
    # psycopg wants a plain libpq URL, not the SQLAlchemy "+psycopg" form.
    url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(url) as conn:
        with conn.transaction():
            for name, quota, ref in PLANS:
                conn.execute(
                    "INSERT INTO plans (name, quota_units, pricing_ref) "
                    "VALUES (%s, %s, %s) ON CONFLICT (name) DO NOTHING",
                    (name, quota, ref),
                )
            for slug, name, plan in TENANTS:
                conn.execute(
                    "INSERT INTO tenants (slug, name, plan_id) "
                    "SELECT %s, %s, id FROM plans WHERE name = %s "
                    "ON CONFLICT (slug) DO NOTHING",
                    (slug, name, plan),
                )
    print("seed complete")


if __name__ == "__main__":
    main()