"""Exact scalar pixel-intersection oracle for the bounded population reducer."""
import numpy as np
import pytest
import rasterio
from affine import Affine
from rasterio.warp import transform_geom
from shapely.geometry import Polygon,box,mapping,shape,MultiPolygon
from app.services.disaster import population_in_geometry

@pytest.mark.parametrize('rotated',[False,True])
@pytest.mark.parametrize('crs',['EPSG:4326','EPSG:3857'])
def test_population_matches_exact_pixel_oracle(tmp_path,rotated,crs):
    transform=Affine.translation(114,31)@Affine.rotation(17 if rotated else 0)@Affine.scale(.01,-.01)
    if crs=='EPSG:3857':transform=Affine.translation(12700000,3500000)@Affine.rotation(17 if rotated else 0)@Affine.scale(100,-100)
    def polygon(points):return Polygon([transform@p for p in points])
    outer=polygon([(1.2,.7),(10.5,1.1),(8.9,10.3),(1.5,9.7)])
    hole=polygon([(4,4),(6,4),(6,6),(4,6)])
    region=outer.difference(hole)
    wgs=shape(transform_geom(crs,'EPSG:4326',mapping(region)))
    region=shape(transform_geom('EPSG:4326',crs,mapping(wgs)))
    data=np.arange(144,dtype='float32').reshape(12,12)
    data[2,2]=-9999;data[3,3]=np.nan;data[7,7]=-3;data[8,8]=np.inf
    path=tmp_path/'population.tif'
    with rasterio.open(path,'w',driver='GTiff',width=12,height=12,count=1,dtype='float32',crs=crs,transform=transform,nodata=-9999) as dst:dst.write(data,1)
    total=covered=valid=0.
    for row in range(12):
        for col in range(12):
            cell=polygon([(col,row),(col+1,row),(col+1,row+1),(col,row+1)])
            fraction=region.intersection(cell).area/cell.area
            covered+=fraction
            if np.isfinite(data[row,col]) and data[row,col]>=0:
                valid+=fraction;total+=float(data[row,col])*fraction
    result=population_in_geometry(wgs,path)
    assert result['population']==pytest.approx(round(total,2),abs=.01)
    assert result['population_coverage']==pytest.approx(round(valid/covered,4),abs=.0001)


def test_full_blocks_holes_and_disjoint_windows(tmp_path):
    path=tmp_path/'blocks.tif';n=768
    transform=Affine.translation(114,31)@Affine.scale(.001,-.001)
    data=np.full((n,n),10,dtype='float32');data[100:200,100:200]=-9999
    with rasterio.open(path,'w',driver='GTiff',width=n,height=n,count=1,dtype='float32',crs='EPSG:4326',transform=transform,nodata=-9999) as dst:dst.write(data,1)
    def block(x,y,w,h):
        a,b=transform@(x,y);c,d=transform@(x+w,y+h);return box(a,d,c,b)
    region=MultiPolygon([block(0,0,256,256),block(512,512,256,256)])
    result=population_in_geometry(region,path)
    assert result['population']==pytest.approx((2*256**2-100**2)*10,abs=.01)
    assert result['population_coverage']==round((2*256**2-100**2)/(2*256**2),4)
    assert population_in_geometry(box(0,0,1,1),path)['population_coverage']==0
