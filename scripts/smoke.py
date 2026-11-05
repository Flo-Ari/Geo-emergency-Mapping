"""Read-only smoke check against an instance with the built-in 12-point sample."""
import json
import os
import urllib.request

base = os.environ.get('API_URL', 'http://127.0.0.1:8008')


def call(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(base + path, data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


assert call('/api/health')['status'] == 'ok'
all_points = call('/api/pois')
assert all_points['total'] == 12, 'Use a dedicated instance containing only the built-in sample'
assert call('/api/pois?category=%E5%8C%BB%E9%99%A2')['total'] == 4
region = {'type': 'Polygon', 'coordinates': [[[114.28,30.55],[114.33,30.55],[114.33,30.61],[114.28,30.61],[114.28,30.55]]]}
result = call('/api/analysis/within', {'geometry': region})
assert {f['properties']['name'] for f in result['features']} == {'示例医院 A','示例医院 B','示例学校 A','示例公园 A'}
assert call('/api/pois?name=not-present')['total'] == 0
print('PASS: health, 12 POIs, 4 hospitals, exact 4-point region, empty result')
