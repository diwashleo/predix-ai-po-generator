"""Update sales_history unique constraint to include order_id

Revision ID: 62b7426c3624
Revises: 476797724d43
Create Date: 2026-02-10 17:18:47.807187

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '62b7426c3624'
down_revision: Union[str, Sequence[str], None] = '476797724d43'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
