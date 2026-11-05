"""Validate the complete upload before any write; dataset and features share a transaction."""
import csv
import hashlib
import io
import json
from pathlib import Path
from pydantic import ValidationError
from sqlalchemy import select, insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from app.models.spatial import Dataset, POI
from app.schemas.spatial import ImportCollection, ImportResult, Layer

MAX_UPLOAD_BYTES = 2 * 1024 * 1024


def parse_upload(content: bytes, filename: str) -> ImportCollection:
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError('文件不能超过 2 MiB')
    try:
        decoded = content.decode('utf-8-sig')
        if Path(filename).suffix.lower() == '.csv':
            reader = csv.DictReader(io.StringIO(decoded))
            if not {'name', 'category', 'longitude', 'latitude'} <= set(reader.fieldnames or []):
                raise ValueError('CSV 必须包含 name, category, longitude, latitude')
            features = []
            for row in reader:
                if len(features) >= 5000:
                    raise ValueError('单次导入最多 5000 条')
                features.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates':
                                 [float(row.pop('longitude')), float(row.pop('latitude'))]},
                                 'properties': row})
            data = {'type': 'FeatureCollection', 'features': features}
        elif Path(filename).suffix.lower() in {'.geojson', '.json'}:
            data = json.loads(decoded, parse_constant=lambda value: (_ for _ in ()).throw(ValueError('不允许 NaN/Infinity')))
        else:
            raise ValueError('仅支持 .geojson、.json 或 .csv')
        return ImportCollection.model_validate(data)
    except (UnicodeError, csv.Error, TypeError, KeyError, ValidationError) as exc:
        raise ValueError('数据格式错误：请检查 UTF-8、字段、Point 几何及 WGS84 经纬度') from exc


def import_pois(session: Session, content: bytes, filename: str, name: str, source: str) -> ImportResult:
    collection = parse_upload(content, filename)
    checksum = hashlib.sha256(content).hexdigest()
    # Unique checksum + ON CONFLICT also makes concurrent reimports safe.
    dataset_id = session.scalar(pg_insert(Dataset).values(name=name, source=source,
        checksum=checksum, srid=4326, feature_count=len(collection.features))
        .on_conflict_do_nothing(index_elements=['checksum']).returning(Dataset.id))
    if dataset_id is None:
        existing = session.scalar(select(Dataset).where(Dataset.checksum == checksum))
        return ImportResult(dataset=Layer.model_validate(existing), duplicate=True)
    session.execute(insert(POI), [{
        'dataset_id': dataset_id, 'name': feature.properties.name,
        'category': feature.properties.category, 'properties': feature.properties.model_dump(),
        'geom': f'SRID=4326;POINT({feature.geometry.coordinates[0]} {feature.geometry.coordinates[1]})'
    } for feature in collection.features])
    dataset = session.get(Dataset, dataset_id)
    return ImportResult(dataset=Layer.model_validate(dataset), duplicate=False)
