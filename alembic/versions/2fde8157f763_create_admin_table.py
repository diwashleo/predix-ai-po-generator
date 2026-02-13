"""Create admin table

Revision ID: 2fde8157f763
Revises: 71fe9c761711
Create Date: 2024-xx-xx xx:xx:xx.xxxxxx

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
import uuid

# revision identifiers, used by Alembic.
revision = '2fde8157f763'
down_revision = '71fe9c761711'
branch_labels = None
depends_on = None


def upgrade():
    # Drop enum if it exists (cleanup from previous failed attempts)
    op.execute("DROP TYPE IF EXISTS adminrole CASCADE")
    
    # Create enum type for admin roles
    op.execute("CREATE TYPE adminrole AS ENUM ('super_admin', 'support', 'analyst')")
    
    # Create admins table
    op.create_table(
        'admins',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('email', sa.String(255), nullable=False, unique=True),
        sa.Column('hashed_password', sa.String(255), nullable=False),
        sa.Column('full_name', sa.String(255), nullable=False),
        sa.Column('role', postgresql.ENUM('super_admin', 'support', 'analyst', name='adminrole', create_type=False), nullable=False, server_default='support'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
        sa.Column('last_login_at', sa.DateTime(), nullable=True),
    )
    
    # Create index on email
    op.create_index('ix_admins_email', 'admins', ['email'])


def downgrade():
    # Drop index
    op.drop_index('ix_admins_email')
    
    # Drop table
    op.drop_table('admins')
    
    # Drop enum type
    op.execute("DROP TYPE IF EXISTS adminrole CASCADE")