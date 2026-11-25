"""The standalone-product check must not hide reverse dependencies through links."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

DEV = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('product_boundary', DEV / 'scripts/verify-product-boundary.py')
boundary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boundary)


class ProductBoundaryTests(unittest.TestCase):
    def setUp(self):
        (DEV / 'artifacts').mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(prefix='boundary-test-', dir=DEV / 'artifacts')
        self.addCleanup(temporary.cleanup)
        self.source = Path(temporary.name) / 'source'
        self.product = Path(temporary.name) / 'product'
        self.source.mkdir()
        self.product.mkdir()
        for name in ['backend', 'frontend', 'deploy', 'data', 'files_for_dev']:
            (self.source / name).mkdir()
        for name in ['docker-compose.yml', '.env.example', 'README.md', 'LICENSE']:
            (self.source / name).write_text('fixture')
        (self.source / 'files_for_dev/helper.py').write_text('developer-only fixture')

    def test_keeps_internal_links_and_excludes_development_and_local_credentials(self):
        (self.source / 'backend/module.py').write_text('product fixture')
        (self.source / 'backend/alias.py').symlink_to('module.py')
        (self.source / 'backend/.env').write_text('synthetic local configuration')
        boundary.copy_product(self.source, self.product)
        self.assertTrue((self.product / 'backend/alias.py').is_symlink())
        self.assertEqual((self.product / 'backend/alias.py').read_text(), 'product fixture')
        self.assertFalse((self.product / 'files_for_dev').exists())
        self.assertFalse((self.product / 'backend/.env').exists())

    def test_rejects_file_link_to_developer_code(self):
        (self.source / 'backend/helper.py').symlink_to('../files_for_dev/helper.py')
        with self.assertRaisesRegex(ValueError, 'escapes'):
            boundary.copy_product(self.source, self.product)

    def test_rejects_top_level_directory_link(self):
        (self.source / 'deploy').rmdir()
        (self.source / 'deploy').symlink_to('files_for_dev', target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'escapes'):
            boundary.copy_product(self.source, self.product)

    def test_rejects_configuration_link(self):
        (self.source / 'docker-compose.yml').unlink()
        (self.source / 'docker-compose.yml').symlink_to('files_for_dev/helper.py')
        with self.assertRaisesRegex(ValueError, 'escapes'):
            boundary.copy_product(self.source, self.product)


if __name__ == '__main__':
    unittest.main()
