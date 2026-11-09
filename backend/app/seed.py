"""Idempotent startup import for image-bundled default data, retaining all user data."""
import os
from pathlib import Path
from sqlalchemy.orm import Session
from app.core.database import engine
from app.services.importer import import_pois
from app.services.raster_assets import ensure_population

def main():
    seed=Path(os.getenv('SEED_ROOT','/opt/geoemercency-seed'))
    sample=seed/'poi/wuhan-demo.geojson'
    if not sample.is_file():return
    with Session(engine) as db,db.begin():
        import_pois(db,sample.read_bytes(),'wuhan-demo.geojson','武汉合成测试点','项目自建合成数据 · CC0-1.0 · 非真实设施')
        ensure_population(db)
    print('Default data ready; existing user data retained.')
if __name__=='__main__':main()
