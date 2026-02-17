"""add shopify_subscription_id to stores

Revision ID: b37e3f54b349
Revises: 1c0a2136cf68
Create Date: 2026-02-16 22:42:52.675934

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b37e3f54b349'
down_revision: Union[str, Sequence[str], None] = '1c0a2136cf68'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('stores', sa.Column('shopify_subscription_id', sa.String(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('stores', 'shopify_subscription_id')
