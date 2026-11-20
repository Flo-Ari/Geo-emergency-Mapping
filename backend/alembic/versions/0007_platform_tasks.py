"""User-owned CLI/browser task bridge and generated cartographic artifacts."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision='0007'
down_revision='0006'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('platform_tasks',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('user_id',sa.Integer(),sa.ForeignKey('user_accounts.id',ondelete='CASCADE'),nullable=False),sa.Column('action',sa.String(80),nullable=False),sa.Column('status',sa.String(20),nullable=False),sa.Column('arguments',postgresql.JSONB(),nullable=False),sa.Column('result',postgresql.JSONB(),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False))
    op.create_index('ix_platform_tasks_user_id','platform_tasks',['user_id'])

def downgrade():op.drop_table('platform_tasks')
