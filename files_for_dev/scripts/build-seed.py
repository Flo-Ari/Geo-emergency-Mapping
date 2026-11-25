"""Package only default assets, without databases, user files, secrets or acquired results."""
import argparse,gzip,hashlib,json,tarfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser();parser.add_argument('--population',type=Path,required=True);parser.add_argument('--output',type=Path,default=root/'files_for_dev/artifacts/seeds');args=parser.parse_args()
files={'admin/中国_县.geojson':root/'data/中国行政区划_区县/中国_县.geojson','poi/wuhan-demo.geojson':root/'data/wuhan-demo.geojson','models/demo-models.geojson':root/'backend/app/data/demo-models.geojson','models/landmark.gltf':root/'frontend/public/models/landmark.gltf','SOURCES.md':root/'data/SOURCES.md','population/landscan-mosaic-2025-ambient_China.tif':args.population}
args.output.mkdir(parents=True,exist_ok=True);archive=args.output/'geoemercency-default-seed-v1.tar.gz';manifest={'version':'default-seed-v1','repository':'Flo-Ari/GeoInsight-Agent','asset':archive.name,'files':[]}
with archive.open('wb') as out,gzip.GzipFile(filename='',fileobj=out,mode='wb',mtime=0) as zipped,tarfile.open(fileobj=zipped,mode='w|') as tar:
    for name,path in sorted(files.items()):
        size=path.stat().st_size
        with path.open('rb') as file:checksum=hashlib.file_digest(file,'sha256').hexdigest()
        manifest['files'].append({'path':name,'bytes':size,'sha256':checksum})
        item=tarfile.TarInfo(name);item.size=size;item.mode=0o644;item.mtime=0
        with path.open('rb') as file:tar.addfile(item,file)
with archive.open('rb') as file:manifest['sha256']=hashlib.file_digest(file,'sha256').hexdigest()
manifest['bytes']=archive.stat().st_size
(root/'backend/seed-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
print(f'Seed archive: {archive}; {manifest["bytes"]} bytes; SHA256 {manifest["sha256"]}')
