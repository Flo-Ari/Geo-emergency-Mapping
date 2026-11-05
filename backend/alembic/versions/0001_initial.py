"""Initial POI storage, metadata and spatial index."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from geoalchemy2 import Geometry

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute('CREATE EXTENSION IF NOT EXISTS postgis')
    op.create_table('datasets',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('source', sa.String(500), nullable=False),
        sa.Column('checksum', sa.String(64), nullable=False, unique=True),
        sa.Column('srid', sa.Integer(), nullable=False),
        sa.Column('feature_count', sa.Integer(), nullable=False),
        sa.Column('imported_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_table('pois',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('dataset_id', sa.Integer(), sa.ForeignKey('datasets.id'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('category', sa.String(80), nullable=False),
        sa.Column('properties', JSONB(), nullable=False),
        sa.Column('geom', Geometry('POINT', srid=4326, spatial_index=False), nullable=False))
    op.create_index('idx_pois_geom', 'pois', ['geom'], postgresql_using='gist')
    op.create_index('ix_pois_category', 'pois', ['category'])
    op.create_index('ix_pois_dataset_id', 'pois', ['dataset_id'])
    op.create_check_constraint('ck_datasets_srid', 'datasets', 'srid = 4326')
    op.create_check_constraint('ck_datasets_count', 'datasets', 'feature_count > 0')
    op.create_check_constraint('ck_pois_coordinates', 'pois',
        'NOT ST_IsEmpty(geom) AND ST_IsValid(geom) AND ST_X(geom) BETWEEN -180 AND 180 AND ST_Y(geom) BETWEEN -90 AND 90')


def downgrade():
    op.drop_table('pois')
    op.drop_table('datasets')
