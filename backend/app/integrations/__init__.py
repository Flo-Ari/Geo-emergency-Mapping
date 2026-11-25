"""Explicit adapters for embedded third-party tools; no arbitrary plugin loading."""
from dataclasses import dataclass
from importlib import import_module


@dataclass(frozen=True)
class ToolRegistration:
    name: str
    module: str
    license: str
    execution: str


TOOLS = {
    'geofetch': ToolRegistration('basic-geoinfo-fetch', 'app.integrations.geofetch', 'Apache-2.0', 'isolated worker process'),
}


def get_tool(name: str):
    """Only registered adapters can be accessed by the application."""
    if name not in TOOLS:
        raise ValueError(f'Unsupported integration: {name}')
    return import_module(TOOLS[name].module).adapter
