import json
import pytest
from sqlalchemy import select,func
from app.api.workspace import insert_collection
from app.gis.operations import geometry,polygon_area,dissolve
from app.services import range_analysis


def test_authoritative_measurement_uses_postgis_spheroid_and_rejects_bowtie(client):
    distance=client.post('/api/tools/measure',json={'kind':'distance','coordinates':[[0,0],[1,0]]})
    assert distance.status_code==200,distance.text
    assert distance.json()['engine']=='postgis' and not distance.json()['approximate']
    assert distance.json()['meters']==pytest.approx(111319.490793,abs=.001)
    invalid=client.post('/api/tools/measure',json={'kind':'area','coordinates':[[0,0],[1,1],[0,1],[1,0]]})
    assert invalid.status_code==422


def test_database_dissolve_preserves_holes_and_removes_overlap(session):
    outer={'type':'Polygon','coordinates':[[[114,30],[115,30],[115,31],[114,31],[114,30]],[[114.2,30.2],[114.2,30.8],[114.8,30.8],[114.8,30.2],[114.2,30.2]]]}
    raw,area=dissolve(session,[outer,outer])
    expected=session.scalar(select(polygon_area(geometry(outer))))
    assert area==pytest.approx(expected,abs=.01)
    assert session.scalar(select(func.ST_IsValid(geometry(raw))))
    assert len(raw['coordinates'])==2
    empty,value=dissolve(session,[])
    assert value==0 and empty['type'] in {'GeometryCollection','MultiPolygon','Polygon'}


def test_full_layer_statistics_deduplicate_overlapping_polygons_in_database(client,session,polygon,monkeypatch):
    mask,_=insert_collection(session,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':polygon,'properties':{}}]},'范围','test mask')
    target,_=insert_collection(session,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':polygon,'properties':{'name':str(i)}} for i in range(3)]},'重叠地块','test overlap')
    monkeypatch.setattr(range_analysis,'population_in_geometry',lambda *a:{'population':0,'population_coverage':1,'population_method':'fixture'})
    result=client.post('/api/tools/range-analysis',json={'range_layer_id':-10000-mask.id,'target_layer_ids':[-10000-target.id]})
    assert result.status_code==200,result.text
    data=result.json();assert len(data['layers'])==1
    item=data['layers'][0]
    assert item['feature_count']==3 and item['fully_within']==3
    assert item['area_m2']==pytest.approx(data['area_m2'],abs=.01)
    assert 'PostGIS' in data['count_method']
    only_range=client.post('/api/tools/range-analysis',json={'range_layer_id':-10000-mask.id,'target_layer_ids':[]})
    assert only_range.status_code==200 and only_range.json()['layers']==[]

    invalid_population=client.post('/api/tools/range-analysis',json={'range_layer_id':-10000-mask.id,'target_layer_ids':[-10000-target.id],'population_layer_id':-1})
    assert invalid_population.status_code==200
    assert invalid_population.json()['population'] is None and invalid_population.json()['warning']
    assert invalid_population.json()['layers'][0]['feature_count']==3


def test_thousands_of_source_points_are_counted_beyond_browser_viewport_budget(client,session,seeded,polygon):
    from sqlalchemy import insert
    from app.models.spatial import POI
    session.execute(insert(POI),[{'dataset_id':seeded.dataset.id,'name':f'大图层测试点 {i}','category':'测试','properties':{},'geom':f'SRID=4326;POINT({114.21+(i%100)*.001} {30.51+(i//100)*.001})'} for i in range(6000)])
    mask,_=insert_collection(session,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':polygon,'properties':{}}]},'大图层范围','isolated test')
    result=client.post('/api/tools/range-analysis',json={'range_layer_id':-10000-mask.id,'target_layer_ids':[seeded.dataset.id],'population_layer_id':-1})
    assert result.status_code==200,result.text
    assert result.json()['layers'][0]['feature_count']==6003
    assert result.json()['layers'][0]['fully_within']==6003
