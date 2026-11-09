"""External resource catalogue, live reports and cached news."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
revision='0005'
down_revision='0004'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('external_resources',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('key',sa.String(120),nullable=False,unique=True),sa.Column('name',sa.String(200),nullable=False),sa.Column('importer',sa.String(120),nullable=False),sa.Column('resource_type',sa.String(30),nullable=False),sa.Column('origin',sa.String(30),nullable=False),sa.Column('content',sa.Text(),nullable=False),sa.Column('category',sa.String(30),nullable=False),sa.Column('location',JSONB(),nullable=False),sa.Column('meta',JSONB(),nullable=False),sa.Column('layer_id',sa.Integer(),sa.ForeignKey('workspace_data.id')),sa.Column('discovered_at',sa.DateTime(timezone=True),nullable=False),sa.Column('imported_at',sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False))
    op.create_index('ix_external_resources_origin','external_resources',['origin'])
    op.create_index('ix_external_resources_discovered_at','external_resources',['discovered_at'])

def downgrade():
    op.drop_table('external_resources')
