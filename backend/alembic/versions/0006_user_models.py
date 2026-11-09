"""Durable user identities, logins and encrypted model configurations."""
from alembic import op
import sqlalchemy as sa
revision='0006'
down_revision='0005'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('user_accounts',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('username',sa.String(80),unique=True),sa.Column('password_hash',sa.Text()),sa.Column('device_hash',sa.String(64),unique=True),sa.Column('active_model_id',sa.Integer()),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()))
    op.create_table('user_logins',sa.Column('token_hash',sa.String(64),primary_key=True),sa.Column('user_id',sa.Integer(),sa.ForeignKey('user_accounts.id',ondelete='CASCADE'),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()))
    op.create_index('ix_user_logins_user_id','user_logins',['user_id'])
    op.create_table('user_models',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('user_id',sa.Integer(),sa.ForeignKey('user_accounts.id',ondelete='CASCADE'),nullable=False),sa.Column('base_url',sa.String(500),nullable=False),sa.Column('model',sa.String(160),nullable=False),sa.Column('provider',sa.String(40),nullable=False),sa.Column('protocol',sa.String(20),nullable=False),sa.Column('encrypted_key',sa.Text(),nullable=False),sa.Column('send_reasoning',sa.Boolean(),nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()))
    op.create_index('ix_user_models_user_id','user_models',['user_id'])

def downgrade():
    op.drop_table('user_models');op.drop_table('user_logins');op.drop_table('user_accounts')
