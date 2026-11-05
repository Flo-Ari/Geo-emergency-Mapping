"""Only validated parameters enter these ORM expressions; models never supply SQL."""
import json
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.models.spatial import POI
from app.services.viewport import envelope
from app.schemas.spatial import Filters, Polygon, Feature, FeatureCollection


def query_pois(session: Session, filters: Filters, polygon: Polygon | None = None) -> FeatureCollection:
    predicates = []
    if filters.bbox:
        predicates.append(func.ST_Intersects(POI.geom, envelope(filters.bbox)))
    if filters.name:
        predicates.append(POI.name.contains(filters.name, autoescape=True))
    if filters.category:
        predicates.append(POI.category == filters.category)
    if filters.dataset_id:
        predicates.append(POI.dataset_id == filters.dataset_id)
    if polygon:
        region = func.ST_SetSRID(func.ST_GeomFromGeoJSON(polygon.model_dump_json()), 4326)
        # ST_Covers includes boundary points and uses the GiST bounding-box prefilter.
        predicates.append(func.ST_Covers(region, POI.geom))
    total = session.scalar(select(func.count()).select_from(POI).where(*predicates)) or 0
    rows = session.execute(select(POI, func.ST_AsGeoJSON(POI.geom)).where(*predicates)
                           .order_by(POI.id).offset(filters.offset).limit(filters.limit))
    features = [Feature(id=poi.id, geometry=json.loads(geometry), properties={
        **poi.properties, 'name': poi.name, 'category': poi.category, 'dataset_id': poi.dataset_id
    }) for poi, geometry in rows]
    return FeatureCollection(features=features, total=total, limit=filters.limit,
                             offset=filters.offset, truncated=filters.offset + len(features) < total)
