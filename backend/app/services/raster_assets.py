"""Trusted, server-owned raster assets and bounded previews. Never open arbitrary paths/URLs."""
import os
from pathlib import Path
import hashlib
import numpy as np
import rasterio
from rasterio.warp import transform_bounds
from app.models.spatial import WorkspaceData
from sqlalchemy import select, text

POPULATION=Path(os.getenv('POPULATION_PATH','/data/population/landscan-mosaic-2025-ambient_China.tif'))
ASSETS=Path(os.getenv('EXTERNAL_ASSETS_PATH','/var/lib/geoinsight/geofetch/external'))

def asset_path(row):
    asset=row.payload.get('asset','')
    if asset=='population:ambient':return POPULATION
    if asset.startswith('external:'):
        root=ASSETS.resolve();path=(root/asset.removeprefix('external:')).resolve()
        if path.is_relative_to(root) and path.is_file():return path
    if row.payload.get('job'):
        from app.api.fetch import get_job
        job=get_job(row.payload['job']);root=Path(job['output']).resolve();path=(root/row.payload['file']).resolve()
        if row.payload['file'] in job['files'] and path.is_relative_to(root) and path.is_file():return path
    raise ValueError('图层没有可用的本地栅格文件')

def raster_meta(path):
    with rasterio.open(path) as src:
        if not src.crs:raise ValueError('影像缺少坐标参考系')
        return dict(format='GeoTIFF',bounds=list(transform_bounds(src.crs,'EPSG:4326',*src.bounds)),bands=src.count,band_names=[name or f'Band {i+1}' for i,name in enumerate(src.descriptions)],width=src.width,height=src.height,has_geometry=False,range=False,feature_count=0)

def ensure_population(db):
    if not POPULATION.is_file():return
    key='default:landscan-2025-ambient'
    existing=db.scalar(select(WorkspaceData).where(WorkspaceData.checksum==key))
    if existing:
        if existing.name=='人口栅格':existing.name='100m人口栅格'
        return
    db.execute(text('SELECT pg_advisory_xact_lock(7642083)'))
    if db.scalar(select(WorkspaceData.id).where(WorkspaceData.checksum==key)):return
    meta={**raster_meta(POPULATION),'group':'default','raster_role':'population','default_visible':False}
    db.add(WorkspaceData(name='100m人口栅格',source='LandScan Mosaic 2025 · ambient · ORNL · 本地数据',checksum=key,payload={'asset':'population:ambient'},meta=meta));db.flush()

def create_demo_image():
    """Explicitly synthetic before/after 4-band reflectance; never presented as a real satellite image."""
    from rasterio.transform import from_bounds
    ASSETS.mkdir(parents=True,exist_ok=True)
    for epoch in ('before','after'):
        path=ASSETS/f'demo-{epoch}.tif'
        if path.exists():continue
        rng=np.random.default_rng(25);a=np.stack([rng.uniform(.1,.2,(128,128)),rng.uniform(.18,.24,(128,128)),rng.uniform(.45,.55,(128,128)),rng.uniform(.2,.3,(128,128))]).astype('float32')
        if epoch=='after':
            a[0,20:55,15:65]=.65;a[2,20:55,15:65]=.06 # water
            a[2,70:105,65:110]=.06;a[3,70:105,65:110]=.7 # burned
            a[:,45:70,90:115]*=.1 # structural change
        with rasterio.open(path,'w',driver='GTiff',width=128,height=128,count=4,dtype='float32',crs='EPSG:4326',transform=from_bounds(114.20,30.48,114.40,30.68,128,128),nodata=-9999) as dst:
            dst.write(a);dst.descriptions=('Green','Red','NIR','SWIR')
