"""Persist user vectors, drawn ranges and acquisition layer references."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('workspace_data',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('name',sa.String(120),nullable=False),
        sa.Column('source',sa.String(500),nullable=False),
        sa.Column('checksum',sa.String(64),unique=True,nullable=False),
        sa.Column('payload',JSONB(),nullable=False),
        sa.Column('imported_at',sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False))

def downgrade():
    op.drop_table('workspace_data')
