"""Bounded Rasterio spectral screening, PostGIS vector dissolve and LandScan population."""
import math,uuid
import numpy as np
import rasterio
import shapely
from rasterio.windows import from_bounds,Window,transform as window_transform
from rasterio.warp import transform_bounds,transform_geom
from rasterio.vrt import WarpedVRT
from rasterio.features import shapes,rasterize,geometry_window
from shapely.geometry import shape,mapping,box
from pyproj import Geod
from app.services.raster_assets import asset_path,POPULATION
GEOD=Geod(ellps='WGS84')
MAX_PIXELS=6_000_000

def geodesic_area(geom):
    from shapely.geometry.polygon import orient
    if geom.is_empty or geom.geom_type not in {'Polygon','MultiPolygon','GeometryCollection'}:return 0.
    if geom.geom_type=='Polygon':return abs(GEOD.geometry_area_perimeter(orient(geom,sign=1))[0])
    return sum(geodesic_area(g) for g in geom.geoms)

def population_in_geometry(geometry,path=None):
    path=path or POPULATION
    if not path.is_file():raise ValueError('人口栅格不可用，无法估算受灾人口')
    with rasterio.open(path) as src:
        geom=shape(transform_geom('EPSG:4326',src.crs,mapping(geometry)))
        geom=geom.intersection(box(*src.bounds))
        if geom.is_empty:return {'population':0.,'population_coverage':0.,'population_method':'受灾区与人口栅格不相交'}
        win=geometry_window(src,[mapping(geom)])
        if win.width*win.height>MAX_PIXELS:raise ValueError('人口估算范围过大，请放大地图后重试')
        # Convert and prepare once; keep memory bounded to one 256 x 256 block.
        geom_json=mapping(geom);boundary_json=mapping(geom.boundary)
        shapely.prepare(geom)
        total=0.;valid_area=0.;covered_area=0.
        for y in range(int(win.row_off),int(win.row_off+win.height),256):
            for x in range(int(win.col_off),int(win.col_off+win.width),256):
                w=Window(x,y,min(256,win.col_off+win.width-x),min(256,win.row_off+win.height-y));transform=window_transform(w,src.transform)
                dims=(int(w.height),int(w.width))
                footprint=shapely.Polygon([transform@p for p in ((0,0),(dims[1],0),(dims[1],dims[0]),(0,dims[0]))])
                if not geom.intersects(footprint):continue
                a=src.read(1,window=w,masked=True);valid=~np.ma.getmaskarray(a)&np.isfinite(a.data)&(a.data>=0)
                if geom.covers(footprint):
                    total+=float(np.sum(a.data[valid],dtype='float64'));covered_area+=a.size;valid_area+=int(valid.sum())
                    continue
                inside=rasterize([(geom_json,1)],out_shape=dims,transform=transform,fill=0,dtype='uint8').astype(bool)
                boundary=rasterize([(boundary_json,1)],out_shape=dims,transform=transform,fill=0,all_touched=True,dtype='uint8').astype(bool)
                full=inside&~boundary;total+=float(np.sum(a.data[full&valid],dtype='float64'));covered_area+=int(full.sum());valid_area+=int((full&valid).sum())
                rows,cols=np.nonzero(boundary)
                if not len(rows):continue
                # Shapely 2 ufuncs replace a Python/GEOS call for each edge cell.
                # Affine corners also handle rotated pixels without bbox overcount.
                offsets=np.array([[0,0],[1,0],[1,1],[0,1],[0,0]])
                px=cols[:,None]+offsets[:,0];py=rows[:,None]+offsets[:,1]
                corners=np.stack((transform.a*px+transform.b*py+transform.c,
                                  transform.d*px+transform.e*py+transform.f),axis=-1)
                pixels=shapely.polygons(corners)
                local_geom=geom.intersection(footprint)
                fractions=shapely.area(shapely.intersection(local_geom,pixels))/shapely.area(pixels)
                covered_area+=float(np.sum(fractions,dtype='float64'))
                selected=valid[rows,cols]
                valid_area+=float(np.sum(fractions[selected],dtype='float64'))
                total+=float(np.sum(a.data[rows[selected],cols[selected]]*fractions[selected],dtype='float64'))
        return {'population':round(total,2),'population_coverage':round(valid_area/max(covered_area,1e-12),4),'population_method':'LandScan ambient 人数/像元；边界按覆盖比例加权，假设像元内人口均匀分布'}

def analyse(row,reference,bounds,hazard,green,nir,swir,threshold,*,db):
    path=asset_path(row)
    with rasterio.open(path) as src:
        if not src.crs:raise ValueError('遥感影像缺少坐标系')
        b=transform_bounds('EPSG:4326',src.crs,*bounds)
        clip=box(*b).intersection(box(*src.bounds))
        if clip.is_empty:raise ValueError('当前视图与所选影像不相交')
        win=from_bounds(*clip.bounds,src.transform).round_offsets().round_lengths().intersection(Window(0,0,src.width,src.height))
        if win.width<1 or win.height<1:raise ValueError('当前视图小于一个影像像元')
        if win.width*win.height>MAX_PIXELS:raise ValueError('当前分析范围超过 600 万像元，请放大地图后重试')
        bands=[green,nir] if hazard=='flood' else [nir,swir] if hazard=='fire' else list(range(1,min(src.count,4)+1))
        if max(bands)>src.count:raise ValueError('所选影像没有指定波段，请按影像元数据设置 Green/NIR/SWIR 波段')
        data=src.read(bands,window=win,masked=True).astype('float32');transform=window_transform(win,src.transform)
        valid=(~np.ma.getmaskarray(data)).all(axis=0)&np.isfinite(data.data).all(axis=0)
        before=None
        if reference:
            with rasterio.open(asset_path(reference)) as ref:
                if max(bands)>ref.count:raise ValueError('灾前影像缺少对应波段')
                with WarpedVRT(ref,crs=src.crs,transform=transform,width=int(win.width),height=int(win.height)) as vrt:
                    before=vrt.read(bands,masked=True).astype('float32');valid&=(~np.ma.getmaskarray(before)).all(axis=0)&np.isfinite(before.data).all(axis=0)
        if not valid.any():raise ValueError('当前范围内没有有效影像像元')
        epsilon=1e-8
        if hazard in {'flood','fire'}:
            denom=data[0].data+data[1].data;valid&=np.abs(denom)>epsilon
            index=(data[0].data-data[1].data)/np.where(np.abs(denom)>epsilon,denom,1)
            old=None
            if before is not None:
                d=before[0].data+before[1].data;valid&=np.abs(d)>epsilon;old=(before[0].data-before[1].data)/np.where(np.abs(d)>epsilon,d,1)
            if hazard=='flood':mask=(index>threshold)&(old<=threshold if old is not None else True);method='NDWI 阈值'+('，扣除灾前水体' if old is not None else '（未扣除常年水体）')
            else:mask=(old-index>threshold) if old is not None else (index<threshold);method='dNBR 变化阈值' if old is not None else 'NBR 低值候选区'
        else:
            if before is None:raise ValueError('地震筛查需要同区域灾前影像；仅凭单景不能识别震损')
            score=np.mean(np.abs(data.data-before.data)/np.maximum(np.abs(before.data),epsilon),axis=0);mask=score>threshold;method='灾前/灾后相对辐射变化筛查（不等同于建筑震损鉴定）'
        mask&=valid
        polygons=[]
        for geometry,value in shapes(mask.astype('uint8'),mask=mask,transform=transform):
            if value!=1:continue
            if len(polygons)>=5000:raise ValueError('候选区域碎片过多，请调整阈值或缩小范围')
            polygons.append(transform_geom(src.crs,'EPSG:4326',geometry))
        from app.gis.operations import dissolve
        raw,area=dissolve(db,polygons)
        geom=shape(raw)
        population=population_in_geometry(geom) if not geom.is_empty else {'population':0.,'population_coverage':1.,'population_method':'没有检测到候选受灾像元'}
        return {'geometry':mapping(geom),'area_m2':round(area,2),'pixel_count':int(mask.sum()),'valid_pixels':int(valid.sum()),'method':method,'threshold':threshold,'synthetic':bool(row.meta.get('synthetic')),'screening_only':True,**population}
