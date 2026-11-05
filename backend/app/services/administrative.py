"""Local CGCS2000 county boundaries; parents are unions of supplied polygons only."""
import json
import os
from functools import lru_cache
from pathlib import Path
from pyproj import Transformer
from shapely import make_valid, transform
from shapely.geometry import shape, mapping, Polygon, MultiPolygon
from shapely.ops import unary_union

DATA = Path(__file__).resolve().parents[1] / 'data'

@lru_cache(maxsize=1)
def boundaries():
    path = Path(os.environ.get('ADMIN_BOUNDARIES_PATH', '/data/admin/中国_县.geojson'))
    raw = json.loads(path.read_text(encoding='utf-8'))
    convert = Transformer.from_crs(4490, 4326, always_xy=True).transform
    result = {}
    for f in raw['features']:
        code = str(f['properties'].get('gb', ''))[-6:]
        if len(code) != 6 or not code.isdigit() or f['geometry']['type'] not in {'Polygon', 'MultiPolygon'}:
            continue
        geom = make_valid(transform(shape(f['geometry']), convert, interleaved=False))
        if not isinstance(geom, (Polygon, MultiPolygon)):
            geom = unary_union([g for g in geom.geoms if isinstance(g, (Polygon, MultiPolygon))])
        result[code] = (f['properties']['name'], geom)
    return result

@lru_cache(maxsize=1)
def tree():
    provinces = {p['code']:p['name'] for p in json.loads((DATA/'admin-provinces.json').read_text())}
    provinces.update({'71':'台湾省','81':'香港特别行政区','82':'澳门特别行政区'})
    cities = {c['code']:c['name'] for c in json.loads((DATA/'admin-cities.json').read_text())}
    cities.update({'7100':'台湾省','8101':'香港特别行政区','8200':'澳门特别行政区'})
    root = {'code':'CN','name':'中国','level':'country','children':[]}
    groups = {}
    for code, (name, _) in sorted(boundaries().items()):
        p, c = code[:2], code[:4]
        if p not in groups:
            node = {'code':p,'name':provinces.get(p,p),'level':'province','children':[]}
            groups[p] = (node,{})
            root['children'].append(node)
        node, children = groups[p]
        if c not in children:
            city_name = cities.get(c, '省直辖县级行政区' if c.endswith('90') else c)
            if p in {'11','12','31','50'}: city_name = provinces[p] if c.endswith('01') else provinces[p]+'辖县'
            city = {'code':c,'name':city_name,'level':'city','children':[]}
            children[c] = city; node['children'].append(city)
        children[c]['children'].append({'code':code,'name':name,'level':'county'})
    return root

@lru_cache(maxsize=48)
def resolve_codes(codes:tuple[str,...]):
    available = boundaries()
    chosen = []
    for code in codes:
        matches = [g for key, (_,g) in available.items() if code == 'CN' or key.startswith(code)]
        if not matches or (code != 'CN' and len(code) not in {2,4,6}):
            raise ValueError('行政区代码不存在于本地数据中')
        chosen.extend(matches)
    if not chosen: raise ValueError('请至少选择一个行政区域')
    return mapping(unary_union(chosen))

@lru_cache(maxsize=1)
def map_collection():
    # Small, topology-preserving outlines for display. Full resolution remains the clipping source.
    return {'type':'FeatureCollection','features':[{'type':'Feature','id':i,'properties':{'name':name,'code':code},'geometry':mapping(geom.simplify(.001, preserve_topology=True))} for i,(code,(name,geom)) in enumerate(boundaries().items())]}
