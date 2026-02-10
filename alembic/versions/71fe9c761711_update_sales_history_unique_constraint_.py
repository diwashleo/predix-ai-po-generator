"""Update sales_history unique constraint to include order_id

Revision ID: 71fe9c761711
Revises: 62b7426c3624
Create Date: 2026-02-10 19:15:20.776089

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '71fe9c761711'
down_revision: Union[str, Sequence[str], None] = '62b7426c3624'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
