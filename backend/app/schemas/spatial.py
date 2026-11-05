from datetime import datetime
from typing import Annotated, Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from shapely.geometry import shape
from shapely.validation import explain_validity
from app.schemas.bounds import BBox

Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Position = tuple[Longitude, Latitude]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Point(StrictModel):
    type: Literal['Point'] = 'Point'
    coordinates: Position


class Polygon(StrictModel):
    type: Literal['Polygon'] = 'Polygon'
    coordinates: list[list[Position]] = Field(min_length=1, max_length=30)

    @model_validator(mode='after')
    def valid_region(self):
        if sum(map(len, self.coordinates)) > 1000:
            raise ValueError('多边形最多允许 1000 个顶点')
        for ring in self.coordinates:
            if len(ring) < 4 or ring[0] != ring[-1]:
                raise ValueError('每个环至少四个坐标，且首尾必须闭合')
        geom = shape(self.model_dump())
        if geom.is_empty or not geom.is_valid:
            raise ValueError(f'无效多边形: {explain_validity(geom)}')
        west, south, east, north = geom.bounds
        if east - west > 2 or north - south > 2:
            raise ValueError('第一阶段限制查询跨度不超过经纬各 2 度，不支持跨日期变更线')
        return self


class Filters(StrictModel):
    bbox: BBox | None = None
    name: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=80)
    dataset_id: int | None = Field(default=None, gt=0)
    limit: int = Field(default=100, ge=1, le=500)
    offset: int = Field(default=0, ge=0, le=100000)


class WithinRequest(Filters):
    geometry: Polygon
    srid: Literal[4326] = 4326


class ImportProperties(BaseModel):
    model_config = ConfigDict(extra='allow')
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=80)

    @field_validator('name', 'category')
    @classmethod
    def not_blank(cls, value):
        if not value.strip():
            raise ValueError('名称和类别不能为空')
        return value.strip()


class InputFeature(StrictModel):
    type: Literal['Feature']
    geometry: Point
    properties: ImportProperties
    id: str | int | None = None


class ImportCollection(StrictModel):
    type: Literal['FeatureCollection']
    features: list[InputFeature] = Field(min_length=1, max_length=5000)


class Feature(BaseModel):
    type: Literal['Feature'] = 'Feature'
    id: int
    geometry: Point
    properties: dict[str, Any]


class FeatureCollection(BaseModel):
    type: Literal['FeatureCollection'] = 'FeatureCollection'
    features: list[Feature]
    total: int
    limit: int
    offset: int
    truncated: bool


class Layer(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    source: str
    srid: int
    feature_count: int
    imported_at: datetime
    group: str = 'user'


class ImportResult(BaseModel):
    dataset: Layer
    duplicate: bool


class Health(BaseModel):
    status: str
    database: str
    postgis: str


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody
