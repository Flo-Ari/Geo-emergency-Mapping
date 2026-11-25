import json
import os
from pathlib import Path
import sys

import numpy as np
import rasterio
from rasterio.transform import from_origin

from geofetch import worker

def test_dem_reuses_cache_and_produces_georeferenced_crop(tmp_path, monkeypatch):
    cache = tmp_path/'cache'
    (cache/'dem').mkdir(parents=True)
    tile = cache/'dem'/'Copernicus_DSM_COG_10_N31_00_E104_00_DEM.tif'
    with rasterio.open(tile,'w',driver='GTiff',height=100,width=100,count=1,dtype='float32',crs='EPSG:4326',transform=from_origin(104,32,.01,.01),nodata=-9999) as dst:
        dst.write(np.full((1,100,100),125.,dtype='float32'))
    area = tmp_path/'target.geojson'
    area.write_text(json.dumps({'type':'Polygon','coordinates':[[[104.05,31.05],[104.15,31.05],[104.15,31.15],[104.05,31.15],[104.05,31.05]]]}),encoding='utf-8')
    import requests
    def no_network(*args, **kwargs):
        raise AssertionError('A completed cache must avoid network requests')
    monkeypatch.setattr(requests, 'get', no_network)
    monkeypatch.setattr(requests, 'head', no_network)
    monkeypatch.setattr(worker,'CACHE',cache)
    monkeypatch.setattr(sys,'argv',list(sys.argv))
    monkeypatch.setenv('GEOFETCH_WORK_DIR',str(cache))
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(worker.PROVIDERS/'dem'))
    worker.run('dem',dict(area=str(area),output=str(tmp_path/'result')))
    products=list((tmp_path/'result'/'dem').glob('*.tif'))
    assert len(products)==1
    with rasterio.open(products[0]) as src:
        assert src.crs.to_epsg()==4326
        assert src.width < 100 and src.height < 100
        assert float(src.read(1,masked=True).mean())==125.
    assert tile.is_file()

def test_population_uses_mounted_source_and_streams_only_requested_area(tmp_path,monkeypatch):
    import numpy as np,rasterio,json
    from rasterio.transform import from_bounds
    from geofetch import worker
    source=tmp_path/'population.tif'
    with rasterio.open(source,'w',driver='GTiff',width=100,height=100,count=1,dtype='float32',crs='EPSG:4326',transform=from_bounds(114,30,115,31,100,100),nodata=-9999) as dst:dst.write(np.ones((1,100,100),dtype='float32'))
    area=tmp_path/'area.geojson';area.write_text(json.dumps({'type':'Polygon','coordinates':[[[114.2,30.2],[114.3,30.2],[114.3,30.3],[114.2,30.3],[114.2,30.2]]]}))
    monkeypatch.setenv('POPULATION_PATH',str(source));worker.run('population',{'area':str(area),'output':str(tmp_path/'result')})
    with rasterio.open(tmp_path/'result/population/population.tif') as cropped:
        assert cropped.width<=12 and cropped.height<=12 and cropped.crs.to_epsg()==4326
        values=cropped.read(1,masked=True).compressed()
        assert len(values)==100 and (values==1).all()
