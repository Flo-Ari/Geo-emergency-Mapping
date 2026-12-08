"""Isolated process RSS, closed-loop threaded throughput and pixel-budget checks."""
import os,time,json,threading,subprocess,sys,statistics,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import rasterio
from rasterio.transform import from_bounds,Affine
from shapely.geometry import box,Polygon
import importlib.util
from app.services.disaster import population_in_geometry,MAX_PIXELS
DEV=Path(__file__).resolve().parents[1]
OUT=DEV/'verification/geotools-capacity';OUT.mkdir(parents=True,exist_ok=True)
LIMIT=2*1024**3

def rss():
    for line in Path('/proc/self/status').read_text().splitlines():
        if line.startswith('VmRSS:'):return int(line.split()[1])*1024

def fn(version):
    if version=='after':return population_in_geometry
    spec=importlib.util.spec_from_file_location('baseline',DEV/'benchmarks/population_before.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod.population_in_geometry

def geometry(case):
    if case=='real':return box(114.2,30.5,114.4,30.7),Path('/population/landscan-mosaic-2025-ambient_China.tif')
    if case=='complex':
        a=np.linspace(0,2*np.pi,129)[:-1];r=np.where(np.arange(128)%2==0,.09,.065)
        return Polygon(np.column_stack((114.3+r*np.cos(a),30.6+r*np.sin(a)))),OUT/'complex.tif'
    w,h=map(int,case.split('x'))
    return box(112,32-h/1024,112+w/1024,32),OUT/(case+'.tif')

def child(version,case,concurrency):
    call=fn(version);geom,path=geometry(case);concurrency=int(concurrency)
    if concurrency:
        reference=call(geom,path) # warm filesystem and GDAL before sampling
    samples=[];stop=threading.Event()
    def monitor():
        while not stop.is_set():samples.append((time.perf_counter(),rss()));stop.wait(.01)
    idle=rss();thread=threading.Thread(target=monitor);thread.start()
    durations=[];error=None;result=None;start=time.perf_counter()
    try:
        if concurrency:
            barrier=threading.Barrier(concurrency+1);deadline=[0.]
            def worker():
                local=[];barrier.wait()
                while time.perf_counter()<deadline[0]:
                    t=time.perf_counter();value=call(geom,path);local.append((time.perf_counter()-t)*1000)
                    if value!=reference:raise AssertionError('Nondeterministic result')
                return local
            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                futures=[pool.submit(worker) for _ in range(concurrency)]
                start=time.perf_counter();deadline[0]=start+2;barrier.wait()
                for future in futures:durations.extend(future.result())
            result=reference
        else:
            t=time.perf_counter();result=call(geom,path);durations=[(time.perf_counter()-t)*1000]
    except ValueError as exc:error=str(exc)
    elapsed=time.perf_counter()-start
    samples.append((time.perf_counter(),rss()));stop.set();thread.join()
    # Time-weighted RSS, including native GEOS/GDAL allocations (not just Python heap).
    spans=[(b[0]-a[0],a[1]) for a,b in zip(samples,samples[1:])]
    average=sum(dt*v for dt,v in spans)/sum(dt for dt,v in spans)
    value=dict(version=version,case=case,concurrency=concurrency,requests=len(durations),elapsed_s=elapsed,throughput_rps=len(durations)/elapsed,latency_mean_ms=statistics.mean(durations) if durations else None,p95_ms=float(np.percentile(durations,95)) if durations else None,rss_idle_mib=idle/1024**2,rss_avg_mib=average/1024**2,rss_peak_mib=max(v for _,v in samples)/1024**2,rss_avg_percent_limit=100*average/LIMIT,samples=len(samples),error=error,result=result)
    print(json.dumps(value,ensure_ascii=False))

def fixture(w,h,name,transform):
    with rasterio.open(OUT/(name+'.tif'),'w',driver='GTiff',width=w,height=h,count=1,dtype='float32',crs='EPSG:4326',transform=transform,nodata=-9999,tiled=True,blockxsize=256,blockysize=256) as dst:
        for y in range(0,h,256):
            n=min(256,h-y);dst.write(np.full((n,w),10,dtype='float32'),1,window=rasterio.windows.Window(0,y,w,n))

def main():
    fixture(512,512,'complex',from_bounds(114.2,30.5,114.4,30.7,512,512))
    for w,h in [(256,256),(1024,1024),(3000,2000),(3001,2000)]:fixture(w,h,f'{w}x{h}',Affine(1/1024,0,112,0,-1/1024,32))
    rows=[]
    def run(version,case,c,repeat):
        process=subprocess.run([sys.executable,__file__,'child',version,case,str(c)],capture_output=True,text=True,timeout=90)
        if process.returncode:raise RuntimeError(process.stderr)
        value=json.loads(process.stdout);value['repeat']=repeat;rows.append(value)
        print(json.dumps(value,ensure_ascii=False),flush=True)
        (OUT/'samples.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    for case in ['real','complex']:
        for c in [1,2,4,8]:
            for repeat in range(3):
                for version in (['before','after'] if repeat%2==0 else ['after','before']):run(version,case,c,repeat)
    for case in ['256x256','1024x1024','3000x2000','3001x2000']:
        for repeat in range(3):
            for version in (['before','after'] if repeat%2==0 else ['after','before']):run(version,case,0,repeat)
    for case in ['real','complex']:
        reference=[r['result'] for r in rows if r['case']==case]
        assert all(r==reference[0] for r in reference)
    for r in rows:
        if r['case']=='3000x2000':assert r['result']['population']==60_000_000 and r['error'] is None
        if r['case']=='3001x2000':assert r['error'] and '范围过大' in r['error']
    meta=dict(memory_limit_bytes=LIMIT,cpu_max=Path('/sys/fs/cgroup/cpu.max').read_text().strip(),memory_max=Path('/sys/fs/cgroup/memory.max').read_text().strip(),host_visible_memory=Path('/proc/meminfo').read_text().splitlines()[0],cpu_model=next((x for x in Path('/proc/cpuinfo').read_text().splitlines() if x.startswith('model name')),''),pixel_limit=MAX_PIXELS,python=sys.version,baseline_sha256=hashlib.sha256((DEV/'benchmarks/population_before.py').read_bytes()).hexdigest(),optimized_sha256=hashlib.sha256(Path('/source/app/services/disaster.py').read_bytes()).hexdigest(),method='Fresh process per cell/repeat; single process with 1/2/4/8 threads; 2s closed-loop load plus drain; 3 alternating paired repetitions; warmup before load; RSS sampled every 10ms and time weighted; RSS includes native allocations but excludes OS file cache; two CPUs, 2GiB, swap disabled; no HTTP, no database; capacity samples cold process but OS cache uncontrolled')
    (OUT/'environment.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
    for p in OUT.glob('*.tif'):p.unlink()

if __name__=='__main__':
    if len(sys.argv)>1:child(*sys.argv[2:])
    else:main()
