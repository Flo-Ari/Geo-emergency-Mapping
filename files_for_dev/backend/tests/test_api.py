import json
from sqlalchemy import text
from app.main import app
from app.core.database import get_session


def test_health_and_index(client, session):
    response = client.get('/api/health')
    assert response.status_code == 200
    assert response.json()['postgis'].startswith('3.')
    assert 'X-Request-ID' in response.headers
    definition = session.scalar(text("SELECT indexdef FROM pg_indexes WHERE indexname = 'idx_pois_geom'"))
    assert 'USING gist' in definition


def test_empty_query(client):
    assert client.get('/api/pois').json()['features'] == []


def test_filter_pagination(client, seeded):
    response = client.get('/api/pois', params={'category': '医院', 'limit': 1})
    body = response.json()
    assert response.status_code == 200
    assert body['total'] == 2 and len(body['features']) == 1 and body['truncated']
    next_page = client.get('/api/pois', params={'category': '医院', 'limit': 1, 'offset': 1}).json()
    assert next_page['features'][0]['id'] != body['features'][0]['id']
    assert not next_page['truncated']


def test_parameters_are_literal(client, seeded):
    assert client.get('/api/pois', params={'name': "' OR 1=1 --"}).json()['total'] == 0
    assert client.get('/api/pois', params={'name': '%'}).json()['total'] == 1
    assert client.get('/api/pois', params={'category': '医院'}).json()['total'] == 2


def test_covers_boundary_and_holes(client, seeded, polygon):
    response = client.post('/api/analysis/within', json={'geometry': polygon})
    assert response.status_code == 200, response.text
    names = {f['properties']['name'] for f in response.json()['features']}
    assert names == {'内部医院', '边界学校', '百分号%设施'}
    polygon['coordinates'].append([[114.29, 30.59], [114.32, 30.59], [114.32, 30.62], [114.29, 30.62], [114.29, 30.59]])
    body = client.post('/api/analysis/within', json={'geometry': polygon}).json()
    assert [f['properties']['name'] for f in body['features']] == ['边界学校']


def test_empty_region(client, seeded):
    region = {'type': 'Polygon', 'coordinates': [[[0,0],[1,0],[1,1],[0,1],[0,0]]]}
    assert client.post('/api/analysis/within', json={'geometry': region}).json()['total'] == 0


def test_invalid_api_requests(client, polygon):
    for params in ({'limit': 501}, {'limit': 0}, {'offset': -1}, {'dataset_id': 0}):
        assert client.get('/api/pois', params=params).status_code == 422
    for data in ({'geometry': polygon, 'srid': 3857}, {}, {'geometry': polygon, 'sql': 'DROP TABLE pois'}):
        assert client.post('/api/analysis/within', json=data).status_code == 422


def test_import_auth_and_idempotence(client, collection, admin_headers):
    content = json.dumps(collection).encode()
    files = {'file': ('test.geojson', content, 'application/geo+json')}
    data = {'name': '样例', 'source': 'synthetic', 'srid': '4326'}
    assert client.post('/api/admin/imports', files=files, data=data).status_code == 401
    first = client.post('/api/admin/imports', files=files, data=data, headers=admin_headers)
    assert first.status_code == 200, first.text
    assert first.json()['duplicate'] is False
    second = client.post('/api/admin/imports', files=files, data=data, headers=admin_headers)
    assert second.json()['duplicate'] is True
    assert client.get('/api/pois').json()['total'] == 4
    layers = client.get('/api/layers').json()
    assert len(layers) == 1 and layers[0]['feature_count'] == 4


def test_atomic_invalid_import(client, collection, admin_headers):
    collection['features'][-1]['geometry']['coordinates'] = [999, 30]
    response = client.post('/api/admin/imports', headers=admin_headers,
        files={'file': ('bad.geojson', json.dumps(collection).encode())}, data={'name': 'bad', 'source': 'test'})
    assert response.status_code == 422
    assert client.get('/api/layers').json() == []
    assert client.get('/api/pois').json()['total'] == 0


def test_upload_size_limit(client, admin_headers):
    response = client.post('/api/admin/imports', headers=admin_headers,
        files={'file': ('big.csv', b'x' * (2 * 1024 * 1024 + 1))}, data={'name': 'big', 'source': 'test'})
    assert response.status_code == 413


def test_real_database_timeout(client, session):
    def slow_database():
        session.execute(text("SET LOCAL statement_timeout = '10ms'"))
        session.execute(text('SELECT pg_sleep(0.1)'))
        yield session
    original = app.dependency_overrides[get_session]
    app.dependency_overrides[get_session] = slow_database
    try:
        response = client.get('/api/health')
        assert response.status_code == 504
        assert response.json()['error']['code'] == 'query_timeout'
    finally:
        app.dependency_overrides[get_session] = original


def test_openapi_contract(client):
    schema = client.get('/openapi.json').json()
    for path in ('/api/health', '/api/layers', '/api/pois', '/api/analysis/within', '/api/admin/imports'):
        assert path in schema['paths']
