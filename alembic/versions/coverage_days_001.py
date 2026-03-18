"""add coverage days and user edit tracking

Revision ID: coverage_days_001
Revises: share_po_001
Create Date: 2026-02-23
"""
from alembic import op
import sqlalchemy as sa


revision = 'coverage_days_001'
down_revision = 'share_po_001'  # chains after the share PO migration
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Add default_coverage_days and moq to vendors
    op.add_column('vendors', sa.Column(
        'default_coverage_days', sa.Integer(), nullable=True, server_default='30',
        comment='Default coverage days for reorder drafts (default: 30)'
    ))
    op.add_column('vendors', sa.Column(
        'moq', sa.Integer(), nullable=True,
        comment='Minimum order quantity'
    ))

    # 2. Add coverage_days and is_user_edited to vendor_draft_items
    op.add_column('vendor_draft_items', sa.Column(
        'coverage_days', sa.Integer(), nullable=True, server_default='30',
        comment='Coverage days used for this item (default: 30)'
    ))
    op.add_column('vendor_draft_items', sa.Column(
        'is_user_edited', sa.Boolean(), nullable=False, server_default='false',
        comment='True if user manually changed suggested_qty'
    ))


def downgrade() -> None:
    op.drop_column('vendor_draft_items', 'is_user_edited')
    op.drop_column('vendor_draft_items', 'coverage_days')
    op.drop_column('vendors', 'moq')
    op.drop_column('vendors', 'default_coverage_days')