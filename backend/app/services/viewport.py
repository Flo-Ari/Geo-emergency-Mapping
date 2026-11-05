"""Validated viewport predicates shared by points, vectors and raster windows."""
from pydantic import Field
from app.schemas.spatial import StrictModel
from sqlalchemy import func


from app.schemas.bounds import BBox, parse_bbox


class Viewport(StrictModel):
    bbox: BBox
    zoom: float = Field(default=12, ge=0, le=24, allow_inf_nan=False)
    limit: int = Field(default=500, ge=1, le=1000)


def envelope(bbox):
    w,s,e,n = parse_bbox(bbox)
    if w<e:return func.ST_MakeEnvelope(w,s,e,n,4326)
    return func.ST_Union(func.ST_MakeEnvelope(w,s,180,n,4326),func.ST_MakeEnvelope(-180,s,e,n,4326))
