"""add share columns to purchase orders

Revision ID: share_po_001
Revises: (your latest revision)
Create Date: 2026-02-23
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers
revision = 'share_po_001'
down_revision = 'b37e3f54b349'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('purchase_orders', sa.Column('share_token', sa.String(64), nullable=True, unique=True))
    op.add_column('purchase_orders', sa.Column('shared_at', sa.DateTime(), nullable=True))
    op.add_column('purchase_orders', sa.Column('share_expires_at', sa.DateTime(), nullable=True))

    # Create index for fast public lookup
    op.create_index('ix_purchase_orders_share_token', 'purchase_orders', ['share_token'])


def downgrade() -> None:
    op.drop_index('ix_purchase_orders_share_token', table_name='purchase_orders')
    op.drop_column('purchase_orders', 'share_expires_at')
    op.drop_column('purchase_orders', 'shared_at')
    op.drop_column('purchase_orders', 'share_token')