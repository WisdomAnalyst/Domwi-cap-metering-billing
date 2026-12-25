"""create core tables and indexes

Revision ID: 8c8165f8d7f8
Revises: 9bd1c57a7a10
Create Date: 2026-12-24 17:17:45.466273

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8c8165f8d7f8'
down_revision: Union[str, Sequence[str], None] = '9bd1c57a7a10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
