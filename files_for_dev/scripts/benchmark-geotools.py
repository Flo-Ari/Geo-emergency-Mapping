"""Paired, warm-cache microbenchmark; generated data are not actual disaster estimates."""
import hashlib
import importlib.util
import json
import platform
import statistics
import tempfile
import time
from pathlib import Path
import numpy as np
import rasterio
import shapely
from rasterio.transform import from_bounds
from shapely.geometry import box,Polygon,MultiPolygon
from app.services.disaster import population_in_geometry as after

DEV=Path(__file__).resolve().parents[1]
ROOT=DEV/'verification/geotools-performance'
ROOT.mkdir(parents=True,exist_ok=True)
BASELINE=DEV/'benchmarks/population_before.py'
spec=importlib.util.spec_from_file_location('population_baseline',BASELINE)
legacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(legacy)
before=legacy.population_in_geometry

def fixtures():
    angles=np.linspace(0,2*np.pi,129)[:-1]
    radii=np.where(np.arange(128)%2==0,.09,.065)
    star=Polygon(np.column_stack((114.3+radii*np.cos(angles),30.6+radii*np.sin(angles))))
    islands=MultiPolygon([box(114.205+i*.038,30.505+j*.038,114.225+i*.038,30.525+j*.038) for i in range(5) for j in range(5)])
    return [('solid_1024',1024,box(114.2,30.5,114.4,30.7)),('complex_128_vertices',512,star),('sparse_25_islands',1024,islands)]

def main():
    results=[]
    with tempfile.TemporaryDirectory(dir=ROOT) as directory:
        for name,size,geom in fixtures():
            path=Path(directory)/(name+'.tif')
            rng=np.random.default_rng(20261208)
            data=rng.uniform(0,200,(size,size)).astype('float32');data[::17,::13]=-9999
            with rasterio.open(path,'w',driver='GTiff',width=size,height=size,count=1,dtype='float32',crs='EPSG:4326',transform=from_bounds(114.2,30.5,114.4,30.7,size,size),nodata=-9999,tiled=True,blockxsize=256,blockysize=256) as dst:dst.write(data,1)
            expected=before(geom,path);actual=after(geom,path)
            assert abs(expected['population']-actual['population'])<=.01,(name,expected,actual)
            assert expected['population_coverage']==actual['population_coverage'],(name,expected,actual)
            times={'before':[],'after':[]}
            for repeat in range(7):
                order=[('before',before),('after',after)]
                if repeat%2:order.reverse()
                for label,fn in order:
                    start=time.perf_counter_ns();result=fn(geom,path);elapsed=(time.perf_counter_ns()-start)/1e6
                    assert abs(expected['population']-result['population'])<=.01
                    times[label].append(elapsed)
            old=statistics.median(times['before']);new=statistics.median(times['after'])
            results.append(dict(case=name,raster_pixels=size*size,timings_ms=times,before_median_ms=old,after_median_ms=new,latency_reduction_percent=(old-new)/old*100,speedup=old/new,before_result=expected,after_result=actual))
            print(json.dumps(results[-1],ensure_ascii=False),flush=True)
    real=Path('/population/landscan-mosaic-2025-ambient_China.tif')
    if real.is_file():
        geom=box(114.2,30.5,114.4,30.7)
        expected=before(geom,real);actual=after(geom,real)
        assert abs(expected['population']-actual['population'])<=.01
        assert expected['population_coverage']==actual['population_coverage']
        times={'before':[],'after':[]}
        for repeat in range(7):
            order=[('before',before),('after',after)]
            if repeat%2:order.reverse()
            for label,fn in order:
                start=time.perf_counter_ns();fn(geom,real);times[label].append((time.perf_counter_ns()-start)/1e6)
        old=statistics.median(times['before']);new=statistics.median(times['after'])
        with rasterio.open(real) as src:meta=dict(width=src.width,height=src.height,crs=str(src.crs),resolution=list(src.res))
        results.append(dict(case='real_LandScan_Wuhan_bbox',bounds=list(geom.bounds),raster=meta,timings_ms=times,before_median_ms=old,after_median_ms=new,latency_reduction_percent=(old-new)/old*100,speedup=old/new,before_result=expected,after_result=actual))
        print(json.dumps(results[-1],ensure_ascii=False),flush=True)
    report=dict(python=platform.python_version(),platform=platform.platform(),numpy=np.__version__,shapely=shapely.__version__,rasterio=rasterio.__version__,optimized_sha256=hashlib.sha256(Path(__import__('app.services.disaster',fromlist=['__file__']).__file__).read_bytes()).hexdigest(),baseline_sha256=hashlib.sha256((BASELINE).read_bytes()).hexdigest(),method='One warmup per version; seven alternating paired repetitions; same process and fixtures; file-open + compute; warm OS cache; not HTTP or cold-cache latency',results=results)
    (ROOT/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
