"""Authoritative vector operations stay in PostGIS; never accept model-generated SQL."""
import json
from sqlalchemy import cast,func,select
from geoalchemy2 import Geography


def geometry(value):
    return func.ST_SetSRID(func.ST_GeomFromGeoJSON(json.dumps(value)),4326)


def polygon_area(value):
    """Metres squared on the WGS84 spheroid; line/point-only intersections have zero area."""
    return func.coalesce(func.ST_Area(cast(func.ST_CollectionExtract(value,3),Geography(srid=4326)),True),0.)


def dissolve(db,geometries):
    """Return only the final union needed for persistence/raster masking, not intermediate polygons."""
    value=geometry({'type':'GeometryCollection','geometries':geometries})
    merged=select(func.ST_UnaryUnion(func.ST_CollectionExtract(func.ST_MakeValid(value),3)).label('geom')).cte('dissolved').prefix_with('MATERIALIZED')
    raw,area=db.execute(select(func.ST_AsGeoJSON(merged.c.geom,17),polygon_area(merged.c.geom))).one()
    return json.loads(raw),float(area)
