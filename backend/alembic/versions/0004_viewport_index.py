"""Viewport indexes; existing payloads and user data remain intact."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from geoalchemy2 import Geometry
revision='0004'
down_revision='0003'
branch_labels=None
depends_on=None


def upgrade():
    op.add_column('workspace_data',sa.Column('meta',JSONB(),nullable=False,server_default='{}'))
    op.execute("""UPDATE workspace_data SET meta=jsonb_build_object(
        'format',COALESCE(payload->'format','"GeoJSON"'::jsonb),
        'feature_count',COALESCE(payload->'feature_count',to_jsonb(jsonb_array_length(COALESCE(payload->'features','[]'::jsonb)))),
        'has_geometry',COALESCE(payload->'has_geometry',to_jsonb(jsonb_array_length(COALESCE(payload->'features','[]'::jsonb))>0)),
        'range',COALESCE(payload->'range',to_jsonb(jsonb_path_exists(payload,'$.features[*].geometry ? (@.type == "Polygon" || @.type == "MultiPolygon")'))),
        'bounds',payload->'bounds')""")
    op.create_table('layer_spatial_indexes',sa.Column('key',sa.String(120),primary_key=True),sa.Column('signature',sa.String(160),nullable=False))
    op.create_table('layer_features',sa.Column('source',sa.String(120),primary_key=True),sa.Column('feature_id',sa.Integer(),primary_key=True),sa.Column('properties',JSONB(),nullable=False),sa.Column('geom',Geometry('GEOMETRY',srid=4326,spatial_index=False),nullable=False))
    op.create_index('idx_layer_features_geom','layer_features',['geom'],postgresql_using='gist')


def downgrade():
    op.drop_table('layer_features')
    op.drop_table('layer_spatial_indexes')
    op.drop_column('workspace_data','meta')
