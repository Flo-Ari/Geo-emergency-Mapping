import json
import pytest
from pydantic import ValidationError
from app.schemas.spatial import Polygon, Point
from app.services.importer import parse_upload


@pytest.mark.parametrize('coordinates', [[181, 30], [114, 91], [float('nan'), 30], [114, 30, 10]])
def test_invalid_coordinates(coordinates):
    with pytest.raises(ValidationError):
        Point(coordinates=coordinates)


@pytest.mark.parametrize('ring', [
    [[0, 0], [1, 0], [1, 1], [0, 1]],  # unclosed
    [[0, 0], [1, 1], [0, 1], [1, 0], [0, 0]],  # bow tie
    [[0, 0], [3, 0], [3, 1], [0, 1], [0, 0]],  # excessive span
    [[0, 0], [0, 0], [0, 0], [0, 0]],  # degenerate
])
def test_invalid_polygon(ring):
    with pytest.raises(ValidationError):
        Polygon(coordinates=[ring])


def test_vertex_limit():
    with pytest.raises(ValidationError, match='1000'):
        Polygon(coordinates=[[[0, 0]] * 1001])


def test_csv_parse():
    result = parse_upload('name,category,longitude,latitude\n测试学校,学校,114.3,30.6\n'.encode(), 'test.csv')
    assert result.features[0].geometry.coordinates == (114.3, 30.6)


@pytest.mark.parametrize('content,filename', [(b'bad', 'a.geojson'), (b'name,latitude\nx,1', 'a.csv'), (b'{}', 'a.txt'), (b'\xff', 'a.geojson'), (b'{}', 'a.geojson')])
def test_invalid_uploads(content, filename):
    with pytest.raises(ValueError):
        parse_upload(content, filename)


def test_reject_old_crs(collection):
    collection['crs'] = {'type': 'name', 'properties': {'name': 'EPSG:3857'}}
    with pytest.raises(ValueError):
        parse_upload(json.dumps(collection).encode(), 'data.geojson')


def test_reject_empty():
    with pytest.raises(ValueError):
        parse_upload(b'{"type":"FeatureCollection","features":[]}', 'empty.geojson')
