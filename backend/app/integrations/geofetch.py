"""Host adapter. The original provider implementation remains in backend/geofetch."""
from dataclasses import dataclass
from pathlib import Path
from geofetch.settings import CATALOG, DATA, SOURCES, RUNTIME
from geofetch.jobs import manager


@dataclass(frozen=True)
class GeofetchAdapter:
    catalog: list
    data: Path
    sources: Path
    runtime: Path
    jobs: object


adapter = GeofetchAdapter(CATALOG, DATA, SOURCES, RUNTIME, manager)
