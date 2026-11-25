"""Writable product data belongs outside application source and package resources."""
import os
from pathlib import Path

DATA_ROOT = Path(os.getenv('APP_DATA_ROOT', str(Path(__file__).resolve().parents[2] / 'data')))
GEOFETCH_ROOT = Path(os.getenv('GEOFETCH_ROOT', str(DATA_ROOT / 'geofetch')))
EXTERNAL_ROOT = Path(os.getenv('EXTERNAL_ASSETS_PATH', str(GEOFETCH_ROOT / 'external')))
REFERENCE_DATA = Path(__file__).resolve().parent / 'reference_data'
