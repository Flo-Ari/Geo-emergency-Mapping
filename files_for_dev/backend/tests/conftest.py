import json
import secrets
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.main import app
from app.core.database import engine, get_session
from app.core.config import get_settings
from app.services.importer import import_pois
from pydantic import SecretStr

# Test authorization uses an ephemeral token, never the real import credential.
get_settings().admin_api_token = SecretStr(secrets.token_hex(32))


@pytest.fixture
def session():
    if not get_settings().postgres_db.endswith('_test'):
        pytest.fail('Database tests require a dedicated database ending with _test')
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection) as db:
            yield db
        transaction.rollback()


@pytest.fixture
def client(session):
    def override():
        yield session
    app.dependency_overrides[get_session] = override
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def collection():
    return {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': coordinates},
         'properties': {'name': name, 'category': category}}
        for name, category, coordinates in [
            ('内部医院', '医院', [114.3, 30.6]),
            ('边界学校', '学校', [114.2, 30.6]),
            ('外部医院', '医院', [114.5, 30.6]),
            ('百分号%设施', '公园', [114.31, 30.61])
        ]]}


@pytest.fixture
def seeded(session, collection):
    return import_pois(session, json.dumps(collection).encode(), 'test.geojson', '测试数据', 'synthetic test')


@pytest.fixture
def polygon():
    return {'type': 'Polygon', 'coordinates': [[[114.2, 30.5], [114.4, 30.5], [114.4, 30.7], [114.2, 30.7], [114.2, 30.5]]]}


@pytest.fixture
def admin_headers():
    return {'Authorization': 'Bearer ' + get_settings().admin_api_token.get_secret_value()}
