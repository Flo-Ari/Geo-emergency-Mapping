import json
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from test_deployment import module, ROOT, manage, runtime_data


class RuntimeDataTests(unittest.TestCase):
    def test_copy_preserves_keys_results_and_historical_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source, target = base / 'old', base / 'new'
            (source / 'users').mkdir(parents=True)
            key = source / 'users/model-key.bin'
            key.write_bytes(b'stable-encryption-key')
            key.chmod(0o600)
            (source / '.runtime/task').mkdir(parents=True)
            job = {'output': '/var/lib/geoinsight/geofetch/data/result'}
            (source / '.runtime/task/job.json').write_text(json.dumps(job))
            (source / 'data/result').mkdir(parents=True)
            (source / 'data/result/map.geojson').write_text('{}')
            (source / 'sources').mkdir()
            (source / 'sources/input.zip').write_bytes(b'external-input')
            runtime_data.copy_runtime(source, target, 'old-volume')
            self.assertEqual((target / 'users/model-key.bin').read_bytes(), key.read_bytes())
            self.assertEqual((target / 'users/model-key.bin').stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads((target / '.runtime/task/job.json').read_text()), job)
            self.assertTrue((target / 'data/result/map.geojson').exists())
            self.assertFalse((target / 'sources').exists())
            self.assertTrue(key.exists())
            runtime_data.copy_runtime(source, target, 'old-volume')
            with self.assertRaises(ValueError):
                runtime_data.copy_runtime(source, target, 'other-volume')

    def test_refuses_existing_user_files_and_external_links(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source, target = base / 'old', base / 'new'
            source.mkdir(); target.mkdir()
            (target / 'important.txt').write_text('keep')
            with self.assertRaises(ValueError):
                runtime_data.copy_runtime(source, target, 'volume')
            self.assertEqual((target / 'important.txt').read_text(), 'keep')
            (source / 'outside').symlink_to(target)
            with self.assertRaises(ValueError):
                runtime_data.copy_runtime(source, base / 'other', 'volume')

    def test_existing_volume_blocks_start_without_migration(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(manage, 'doctor'), patch.object(manage.subprocess, 'run') as run, \
                 patch.object(runtime_data, 'check_migration', return_value='geoinsight_geofetchdata'):
                result = manage.main(['--state-dir', temp, '--no-build', 'start'])
            self.assertEqual(result, 1)
            self.assertFalse(any('up' in call.args[0] for call in run.call_args_list))

    def test_failed_copy_restarts_previously_running_api(self):
        with tempfile.TemporaryDirectory() as temp:
            container = json.dumps([{'State': {'Running': True}, 'Image': 'old-api-image'}])
            def execute(command, **kwargs):
                if command[:2] == ['docker', 'run']:
                    raise subprocess.CalledProcessError(1, command)
            with patch.object(runtime_data, 'check_volume_writers'), patch.object(runtime_data, 'check_migration', return_value='old-volume'), \
                 patch.object(runtime_data.subprocess, 'check_output', side_effect=['old-api', container]), \
                 patch.object(runtime_data.subprocess, 'run', side_effect=execute) as run:
                with self.assertRaises(subprocess.CalledProcessError):
                    runtime_data.migrate(['docker', 'compose'], Path(temp) / 'runtime', 1000, 1000)
            self.assertEqual(run.call_args_list[0].args[0], ['docker', 'stop', 'old-api'])
            self.assertEqual(run.call_args_list[-1].args[0], ['docker', 'start', 'old-api'])
            self.assertFalse(any('rm' in call.args[0] for call in run.call_args_list))

    def test_shared_writer_blocks_migration_before_stopping_api(self):
        with tempfile.TemporaryDirectory() as temp:
            api = {'Id': 'api-full-id', 'Name': '/api', 'State': {'Running': True}, 'Image': 'image',
                   'Mounts': [{'Type': 'volume', 'Name': 'old-volume', 'RW': True}]}
            management = {**api, 'Id': 'management-id', 'Name': '/management'}
            with patch.object(runtime_data, 'check_migration', return_value='old-volume'), \
                 patch.object(runtime_data.subprocess, 'check_output', side_effect=[
                     'api-full-id', json.dumps([api]), 'api-full-id management-id', json.dumps([api, management])]), \
                 patch.object(runtime_data.subprocess, 'run') as run:
                with self.assertRaisesRegex(ValueError, 'management'):
                    runtime_data.migrate(['docker', 'compose'], Path(temp) / 'runtime', 1000, 1000)
                run.assert_not_called()

    def test_writer_appearing_after_api_stop_aborts_and_restores_api(self):
        with tempfile.TemporaryDirectory() as temp:
            container = json.dumps([{'State': {'Running': True}, 'Image': 'image'}])
            with patch.object(runtime_data, 'check_migration', return_value='old-volume'), \
                 patch.object(runtime_data, 'check_volume_writers', side_effect=[None, ValueError('new writer')]), \
                 patch.object(runtime_data.subprocess, 'check_output', side_effect=['api', container]), \
                 patch.object(runtime_data.subprocess, 'run') as run:
                with self.assertRaisesRegex(ValueError, 'new writer'):
                    runtime_data.migrate(['docker', 'compose'], Path(temp) / 'runtime', 1000, 1000)
            self.assertEqual([call.args[0] for call in run.call_args_list],
                             [['docker', 'stop', 'api'], ['docker', 'start', 'api']])

    def test_read_only_volume_consumers_are_allowed(self):
        reader = {'Id': 'reader', 'Name': '/reader', 'State': {'Running': True},
                  'Mounts': [{'Type': 'volume', 'Name': 'old-volume', 'RW': False}]}
        with patch.object(runtime_data.subprocess, 'check_output', side_effect=['reader', json.dumps([reader])]):
            runtime_data.check_volume_writers('old-volume')

    def test_existing_install_configuration_keeps_secret_and_adds_user_runtime(self):
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp)
            (state / '.env').write_text(f"POSTGRES_PASSWORD=keep-me\nGEOFETCH_SOURCES='{state / 'sources'}'\n")
            path = manage.initialize(ROOT, state)
            config = manage.settings(path)
            self.assertEqual(config['POSTGRES_PASSWORD'], 'keep-me')
            self.assertEqual(Path(config['RUNTIME_DATA_ROOT']), state / 'data/geofetch')
            before = path.read_bytes()
            manage.initialize(ROOT, state)
            self.assertEqual(path.read_bytes(), before)

    def test_default_storage_and_reference_paths(self):
        with patch.dict(os.environ, {}, clear=True):
            storage = module('storage_defaults', ROOT / 'backend/app/storage.py')
        self.assertEqual(storage.GEOFETCH_ROOT, ROOT / 'data/geofetch')
        self.assertEqual(storage.EXTERNAL_ROOT, ROOT / 'data/geofetch/external')
        self.assertTrue((storage.REFERENCE_DATA / 'admin-cities.json').is_file())
        with patch.dict(os.environ, {'GEOFETCH_ROOT': '/custom/runtime'}, clear=True):
            storage = module('storage_custom', ROOT / 'backend/app/storage.py')
        self.assertEqual(storage.EXTERNAL_ROOT, Path('/custom/runtime/external'))


if __name__ == '__main__':
    unittest.main()
