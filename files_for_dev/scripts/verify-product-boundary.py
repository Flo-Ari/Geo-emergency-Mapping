"""Build and start product images from a copy with no developer directory or secrets."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[2]
DEV = ROOT / 'files_for_dev'


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def copy_product(source, product):
    """Keep links intact so developer files cannot be silently copied into the product."""
    ignore = shutil.ignore_patterns('node_modules', 'dist', '__pycache__', '*.pyc', '.venv', '*.egg-info', '.env', '.env.*', 'files_for_dev')
    for name in ['backend', 'frontend', 'deploy', 'data']:
        path = source / name
        if path.is_symlink():
            (product / name).symlink_to(os.readlink(path), target_is_directory=True)
        else:
            shutil.copytree(path, product / name, ignore=ignore, symlinks=True)
    for name in ['docker-compose.yml', '.env.example', 'README.md', 'LICENSE']:
        path = source / name
        if path.is_symlink():
            (product / name).symlink_to(os.readlink(path))
        else:
            shutil.copyfile(path, product / name)
    for path in product.rglob('*'):
        if path.is_symlink() and (not path.exists() or not path.resolve().is_relative_to(product.resolve())):
            raise ValueError(f'Product link escapes the standalone copy or targets an excluded file: {path.relative_to(product)}')


def main():
    artifacts = DEV / 'artifacts'
    artifacts.mkdir(exist_ok=True)
    images = []
    prefix = 'geoemergency-boundary-' + uuid.uuid4().hex[:10]
    try:
        with tempfile.TemporaryDirectory(prefix='product-', dir=artifacts) as directory:
            product = Path(directory)
            copy_product(ROOT, product)
            assert not (product / 'files_for_dev').exists()
            run('python3', str(product / 'deploy/init-env.py'))
            run('docker', 'compose', 'config', '--quiet', cwd=product)
            for component, suffix in [('backend', 'api'), ('frontend', 'web')]:
                tag = prefix + '-' + suffix
                images.append(tag)
                options = ['--build-arg', 'DOWNLOAD_SEED=false'] if suffix == 'api' else []
                run('docker', 'build', *options, '-t', tag, str(product / component))

            env = {**os.environ, 'POSTGRES_PASSWORD': uuid.uuid4().hex, 'ADMIN_API_TOKEN': uuid.uuid4().hex}
            container = ['docker', 'run', '--rm', '-e', 'POSTGRES_PASSWORD', '-e', 'ADMIN_API_TOKEN', images[0]]
            schema = subprocess.check_output([*container, 'python', '-c',
                'import json; from app.main import app; print(json.dumps(app.openapi(),ensure_ascii=False,sort_keys=True))'], env=env, text=True)
            baseline = DEV / 'verification/openapi-before.json'
            if baseline.exists():
                assert json.loads(schema) == json.loads(baseline.read_text()), 'Public API schema changed'
            run(*container, 'geoemergency', '--help', env=env)
            run(*container, 'python', '-m', 'app.cli', '--help', env=env)
            # Exercise a real server process without mounting the source or dev directory.
            run(*container, 'python', '-c', '''
import subprocess,time,urllib.request
process=subprocess.Popen(['uvicorn','app.main:app','--host','127.0.0.1','--port','8000'])
try:
    for attempt in range(50):
        try:
            with urllib.request.urlopen('http://127.0.0.1:8000/openapi.json',timeout=2) as response:
                assert response.status==200
            break
        except OSError:time.sleep(.2)
    else:raise RuntimeError('Product API did not start')
finally:
    process.terminate();process.wait(timeout=10)
''', env=env)
            run('docker', 'run', '--rm', images[1], 'nginx', '-t')
            print('PASS: no files_for_dev; clean API/web builds; identical API schema (when baseline exists); both CLI entries; API startup; nginx config.')
    finally:
        for tag in images:
            subprocess.run(['docker', 'image', 'rm', tag], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
