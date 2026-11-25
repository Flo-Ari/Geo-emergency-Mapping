"""Copy legacy runtime data without deleting the source volume or overwriting user files."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

MARKER = '.legacy-migration.json'


def copy_runtime(source: Path, destination: Path, volume: str, uid: int | None = None, gid: int | None = None):
    marker = destination / MARKER
    if marker.exists():
        if json.loads(marker.read_text())['volume'] != volume:
            raise ValueError('目标目录已迁移自另一个数据卷。')
        return
    if destination.exists() and any(p.is_symlink() or (p.is_file() and p.name != '.gitkeep') for p in destination.rglob('*')):
        raise ValueError('目标目录已有数据，拒绝覆盖。请先备份或指定空目录。')
    if destination.is_symlink():
        raise ValueError('目标目录不能是软链接。')
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.geofetch-migrate-', dir=destination.parent))
    try:
        for item in source.iterdir():
            # This was a separate read-only input mount, not owned runtime data.
            if item.name == 'sources':
                continue
            paths = [item, *item.rglob('*')] if item.is_dir() else [item]
            if any(p.is_symlink() for p in paths):
                raise ValueError('旧数据包含软链接，需人工确认其来源后迁移。')
            target = staging / item.name
            if item.is_dir():
                shutil.copytree(item, target)
            else:
                shutil.copy2(item, target)
            for path in paths:
                if path.is_file():
                    copied = staging / path.relative_to(source)
                    def digest(file):
                        value = hashlib.sha256()
                        with file.open('rb') as stream:
                            for block in iter(lambda: stream.read(1024 * 1024), b''):
                                value.update(block)
                        return value.digest()
                    if digest(path) != digest(copied):
                        raise ValueError('数据校验失败，旧数据卷保持不变。')
        (staging / MARKER).write_text(json.dumps({'volume': volume, 'legacy_path': '/var/lib/geoinsight/geofetch'}))
        if uid is not None and gid is not None:
            for path in [staging, *staging.rglob('*')]:
                os.chown(path, uid, gid)
        if destination.exists():
            # Recheck after copying: never remove data written while migration was preparing.
            if any(p.is_symlink() or (p.is_file() and p.name != '.gitkeep') for p in destination.rglob('*')):
                raise ValueError('迁移期间目标目录出现新数据，已停止以免覆盖。')
            shutil.rmtree(destination)
        staging.replace(destination)
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def legacy_volume(base: list[str]) -> str | None:
    config = json.loads(subprocess.check_output(base + ['config', '--format', 'json'], text=True))
    volume = config['name'] + '_geofetchdata'
    names = subprocess.check_output(['docker', 'volume', 'ls', '--format', '{{.Name}}'], text=True).splitlines()
    return volume if volume in names else None


def check_migration(base: list[str], destination: Path) -> str | None:
    volume = legacy_volume(base)
    if volume:
        marker = destination / MARKER
        if marker.is_file() and json.loads(marker.read_text()).get('volume') == volume:
            return None
    return volume


def check_volume_writers(volume: str, allowed_container: str = ''):
    """Fail closed when another running service can modify the migration source."""
    ids = subprocess.check_output(
        ['docker', 'ps', '--no-trunc', '-q', '--filter', f'volume={volume}'], text=True).split()
    if not ids:
        return
    containers = json.loads(subprocess.check_output(['docker', 'inspect', *ids], text=True))
    writers = []
    for container in containers:
        if allowed_container and container['Id'].startswith(allowed_container):
            continue
        if container['State']['Running'] and any(
            mount.get('Type') == 'volume' and mount.get('Name') == volume and mount.get('RW', True)
            for mount in container.get('Mounts', [])
        ):
            writers.append(container.get('Name', container['Id']).lstrip('/'))
    if writers:
        raise ValueError('旧数据卷仍被其他运行服务写入：' + ', '.join(writers)
                         + '。请先协调停止这些服务，再执行迁移；原数据未改动。')


def migrate(base: list[str], destination: Path, uid: int, gid: int):
    volume = check_migration(base, destination)
    if not volume:
        print('没有待迁移的旧数据卷。')
        return
    cid = subprocess.check_output(base + ['ps', '-aq', 'api'], text=True).strip()
    was_running, image = False, 'python:3.12-slim'
    if cid:
        container = json.loads(subprocess.check_output(['docker', 'inspect', cid], text=True))[0]
        was_running, image = container['State']['Running'], container['Image']
    check_volume_writers(volume, cid)
    if was_running:
        subprocess.run(['docker', 'stop', cid], check=True)
    try:
        check_volume_writers(volume)
        destination.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['docker', 'run', '--rm', '--user', '0:0',
                        '--mount', f'type=volume,source={volume},target=/legacy,readonly',
                        '-v', f'{destination.parent}:/destination:z',
                        '-v', f'{Path(__file__).resolve()}:/migration.py:ro,z', image,
                        'python', '/migration.py', '/legacy', f'/destination/{destination.name}',
                        '--volume', volume, '--uid', str(uid), '--gid', str(gid)], check=True)
    except Exception:
        if was_running:
            subprocess.run(['docker', 'start', cid], check=False)
        raise
    print(f'已校验并复制至 {destination}；旧卷保留。请执行 start 构建并启动新版本。')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--volume', required=True)
    parser.add_argument('--uid', type=int)
    parser.add_argument('--gid', type=int)
    args = parser.parse_args()
    copy_runtime(args.source, args.destination, args.volume, args.uid, args.gid)
