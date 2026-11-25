import importlib.util
import os
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


runtime_data = module('runtime_data', ROOT / 'deploy/runtime_data.py')
sys.modules['runtime_data'] = runtime_data
manage = module('manage', ROOT / 'deploy/manage.py')
pack = module('pack', ROOT / 'files_for_dev/scripts/package-installers.py')


class DeploymentTests(unittest.TestCase):
    def test_dotenv_comments_do_not_become_ports_or_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp)
            source = state / 'inputs # original'
            config = state / '.env'
            config.write_text(f"WEB_PORT=8099 # local port\nGEOFETCH_SOURCES='{source}' # local source\nTOKEN=abc#literal\n", encoding='utf-8')
            before = config.read_bytes()
            values = manage.settings(config)
            self.assertEqual(values['WEB_PORT'], '8099')
            self.assertEqual(values['TOKEN'], 'abc#literal')
            self.assertEqual(values['GEOFETCH_SOURCES'], str(source))
            manage.initialize(ROOT, state)
            self.assertTrue((source / 'landcover').is_dir())
            self.assertTrue(config.read_bytes().startswith(before))
            with patch.object(runtime_data, 'check_migration', return_value=None), patch.object(manage, 'doctor'), patch.object(manage.subprocess, 'run'), patch.object(manage.webbrowser, 'open') as browser:
                self.assertEqual(manage.main(['--state-dir', str(state), '--no-build', 'start']), 0)
                browser.assert_called_once_with('http://localhost:8099')

    def test_initialization_preserves_existing_configuration_and_data(self):
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp) / 'user with spaces'
            config = manage.initialize(ROOT, state)
            before = config.read_bytes()
            values = manage.settings(config)
            self.assertTrue(values['POSTGRES_PASSWORD'])
            self.assertTrue(values['ADMIN_API_TOKEN'])
            self.assertEqual(Path(values['GEOFETCH_SOURCES']), state / 'data/geofetch_download')
            data = state / 'data/geofetch_download/landcover/user.zip'
            data.write_bytes(b'user-owned')
            manage.initialize(ROOT, state)
            self.assertEqual(config.read_bytes(), before)
            self.assertEqual(data.read_bytes(), b'user-owned')
            if os.name != 'nt':
                self.assertEqual(config.stat().st_mode & 0o777, 0o600)

    def test_custom_input_path_not_replaced(self):
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp)
            external = state / 'custom inputs'
            (state / '.env').write_text(f"GEOFETCH_SOURCES='{external}'\nPOSTGRES_PASSWORD=keep\n")
            manage.initialize(ROOT, state)
            self.assertTrue((external / 'landcover').is_dir())
            self.assertEqual(manage.settings(state / '.env')['POSTGRES_PASSWORD'], 'keep')

    def test_checkout_uses_historical_project_and_installs_are_isolated(self):
        self.assertEqual(manage.state_directory(), ROOT)
        self.assertNotIn('--project-name', manage.compose_command(ROOT, ROOT))
        first = manage.compose_command(ROOT, Path('/tmp/User Data A'))
        self.assertEqual(first, manage.compose_command(ROOT, Path('/tmp/User Data A')))
        self.assertNotEqual(first[-1], manage.compose_command(ROOT, Path('/tmp/User Data B'))[-1])
        self.assertIn('/tmp/User Data A/.env', first)

    def test_installed_user_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'deploy').mkdir()
            (root / 'deploy/installed').touch()
            with patch.object(manage.sys, 'platform', 'win32'), patch.dict(os.environ, {'LOCALAPPDATA': str(root)}):
                self.assertEqual(manage.state_directory(root), root / 'GeoEmergencyMapping/state')
            with patch.object(manage.sys, 'platform', 'darwin'), patch.object(Path, 'home', return_value=root):
                self.assertEqual(manage.state_directory(root), root / 'Library/Application Support/GeoEmergencyMapping')
            with patch.object(manage.sys, 'platform', 'linux'), patch.dict(os.environ, {'XDG_DATA_HOME': str(root)}):
                self.assertEqual(manage.state_directory(root), root / 'geo-emergency-mapping')

    def test_stop_never_removes_volumes(self):
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp)
            manage.initialize(ROOT, state)
            with patch.object(runtime_data, 'check_migration', return_value=None), patch.object(manage, 'doctor'), patch.object(manage.subprocess, 'run') as run:
                self.assertEqual(manage.main(['--state-dir', str(state), 'stop']), 0)
            commands = [call.args[0] for call in run.call_args_list]
            self.assertEqual(commands[-1][-1], 'stop')
            self.assertFalse(any('-v' in cmd or 'down' in cmd for cmd in commands))

    def test_start_no_build_waits_and_never_fetches_credentials(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(runtime_data, 'check_migration', return_value=None), patch.object(manage, 'doctor'), patch.object(manage.subprocess, 'run') as run, \
                 patch.object(manage, 'build_environment') as build, patch.object(manage.webbrowser, 'open') as browser:
                code = manage.main(['--state-dir', temp, '--no-build', '--no-browser', 'start'])
            self.assertEqual(code, 0)
            self.assertIn('--wait', run.call_args_list[-1].args[0])
            build.assert_not_called()
            browser.assert_not_called()

    def test_seed_token_is_only_in_environment(self):
        with patch.dict(os.environ, {'GITHUB_TOKEN': 'test-secret'}, clear=True):
            env = manage.build_environment({})
            self.assertEqual(env['GITHUB_TOKEN'], 'test-secret')
            self.assertNotIn('test-secret', ' '.join(manage.compose_command(ROOT, ROOT)))

    def test_payload_excludes_developer_credentials_and_downloaded_data(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'product'
            pack.payload(output)
            self.assertTrue((output / 'backend/app/integrations/geofetch.py').is_file())
            self.assertTrue((output / 'deploy/installed').is_file())
            self.assertFalse((output / '.env').exists())
            self.assertFalse((output / 'files_for_dev').exists())
            self.assertFalse((output / 'frontend/node_modules').exists())
            self.assertFalse((output / 'sources').exists())
            self.assertFalse(any(p.is_file() for p in (output / 'data/geofetch_download').rglob('*')))
            for path in output.rglob('*'):
                self.assertNotEqual(path.name, '__pycache__')
                self.assertFalse(path.is_symlink())


if __name__ == '__main__':
    unittest.main()
