import pytest
from app.integrations import get_tool, TOOLS


def test_only_registered_third_party_tools_can_be_loaded():
    with pytest.raises(ValueError, match='Unsupported integration'):
        get_tool('os')
    assert TOOLS['geofetch'].license == 'Apache-2.0'


def test_fetch_api_uses_registered_adapter():
    from app.api import fetch
    from geofetch.jobs import manager
    adapter = get_tool('geofetch')
    assert fetch.manager is adapter.jobs is manager
    assert fetch.DATA == adapter.data
    assert fetch.SOURCES == adapter.sources
