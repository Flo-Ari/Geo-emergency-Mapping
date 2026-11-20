from app.management_bridge import migrated


def test_management_owns_control_plane_not_analysis_execution():
    for method,path in [('POST','/api/agent/account/register'),('POST','/api/agent/logout'),('GET','/api/external/resources'),('GET','/api/external/live'),('POST','/api/agent/platform/commands/12/complete'),('GET','/api/agent/platform/artifacts/12')]:
        assert migrated(method,path)
    for method,path in [('POST','/api/agent/chat'),('POST','/api/external/upload'),('GET','/api/external/news'),('PUT','/api/agent/config'),('POST','/api/tools/disaster'),('POST','/api/agent/platform/run')]:
        assert not migrated(method,path)
