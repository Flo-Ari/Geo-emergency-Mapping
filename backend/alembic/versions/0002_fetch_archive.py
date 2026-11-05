"""Keep acquisition products in Postgres after the user confirms a local save."""
from alembic import op
import sqlalchemy as sa
revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('fetch_artifacts',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('job_id',sa.String(64),nullable=False),
        sa.Column('name',sa.Text(),nullable=False),
        sa.Column('bytes',sa.BigInteger(),nullable=False),
        sa.Column('sha256',sa.String(64),nullable=False),
        sa.Column('saved_at',sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
        sa.UniqueConstraint('job_id','name',name='uq_fetch_artifact'))
    op.create_table('fetch_artifact_chunks',
        sa.Column('artifact_id',sa.Integer(),sa.ForeignKey('fetch_artifacts.id',ondelete='CASCADE'),primary_key=True),
        sa.Column('sequence',sa.Integer(),primary_key=True),
        sa.Column('content',sa.LargeBinary(),nullable=False))

def downgrade():
    op.drop_table('fetch_artifact_chunks')
    op.drop_table('fetch_artifacts')
