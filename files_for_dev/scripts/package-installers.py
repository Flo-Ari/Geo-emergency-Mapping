"""Build source-based desktop installers; packaging tools never ship as runtime dependencies."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'files_for_dev/artifacts/installers'
# Product allowlist: never include .env, downloaded inputs, developer files or user artifacts.
TREES = ('backend/app', 'backend/geofetch', 'backend/alembic', 'frontend/src', 'frontend/public',
         'deploy', 'data/中国行政区划_区县')
FILES = ('docker-compose.yml', '.env.example', 'README.md', 'LICENSE',
         'backend/Dockerfile', 'backend/.dockerignore', 'backend/alembic.ini',
         'backend/pyproject.toml', 'backend/requirements.lock', 'backend/requirements-models.lock',
         'backend/seed-manifest.json', 'frontend/Dockerfile', 'frontend/.dockerignore',
         'frontend/index.html', 'frontend/nginx.conf', 'frontend/package.json',
         'frontend/package-lock.json', 'frontend/tsconfig.json', 'frontend/vite.config.ts',
         'data/SOURCES.md', 'data/wuhan-demo.geojson')


def payload(destination: Path, root: Path = ROOT) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for name in TREES:
        src = root / name
        # Reject symlinks, including directory links, to keep private external files out of packages.
        if src.is_symlink() or any(path.is_symlink() for path in src.rglob('*')):
            raise ValueError(f'Unexpected symlink in product payload: {name}')
        shutil.copytree(src, destination / name, ignore=shutil.ignore_patterns(
            '__pycache__', '*.pyc', '.env', '.env.*', 'node_modules', 'dist'), dirs_exist_ok=True)
    for name in FILES:
        src = root / name
        if src.is_symlink():
            raise ValueError(f'Unexpected symlink: {name}')
        (destination / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, destination / name)
    for kind in ('boundaries', 'landcover', 'euluc'):
        (destination / 'data/geofetch_download' / kind).mkdir(parents=True, exist_ok=True)
    (destination / 'deploy/installed').write_text('User state is stored outside this installation.\n')
    for path in destination.rglob('*'):
        if path.is_dir():
            path.chmod(0o755)
        else:
            path.chmod(0o755 if path.name in ('geoemergency-mapping', 'launch', 'start.command') else 0o644)


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def debian_tool(work: Path, script: str) -> None:
    """An isolated disposable compiler container, not a product runtime dependency."""
    run(['docker', 'run', '--rm', '-e', 'LC_ALL=C.UTF-8', '-v', f'{work}:/build:Z', '-w', '/build', 'debian:bookworm-slim',
         'sh', '-ec', script])


def linux_tree(source: Path, destination: Path) -> None:
    shutil.copytree(source, destination / 'usr/lib/geoemergency-mapping')
    for src, dest in (
        ('deploy/linux/geoemergency-mapping', 'usr/bin/geoemergency-mapping'),
        ('deploy/linux/geoemergency-mapping.desktop', 'usr/share/applications/geoemergency-mapping.desktop'),
        ('frontend/public/logo.svg', 'usr/share/icons/hicolor/scalable/apps/geoemergency-mapping.svg'),
        ('LICENSE', 'usr/share/licenses/geoemergency-mapping/LICENSE')):
        target = destination / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / src, target)


def build_deb(work: Path, source: Path, version: str, output: Path) -> Path:
    tree = work / 'deb'
    linux_tree(source, tree)
    meta = tree / 'DEBIAN'
    meta.mkdir()
    (meta / 'control').write_text(f'''Package: geoemergency-mapping
Version: {version}
Section: science
Priority: optional
Architecture: all
Maintainer: Geo-emergency Mapping contributors
Depends: python3 (>= 3.10)
Description: Disaster emergency mapping platform
 Docker Engine/Desktop and Compose v2 are required at runtime.
 GIS services run in linux/amd64 containers; private seeds require credentials.
''')
    target = work / f'geoemergency-mapping_{version}_all.deb'
    if shutil.which('dpkg-deb'):
        run(['dpkg-deb', '--root-owner-group', '--build', str(tree), str(target)])
    else:
        debian_tool(work, f'dpkg-deb --root-owner-group --build deb {target.name}')
    return Path(shutil.copy2(target, output))


def build_rpm(work: Path, source: Path, version: str, output: Path) -> Path:
    if not shutil.which('rpmbuild'):
        raise RuntimeError('RPM 构建需要 rpmbuild（Fedora/RHEL: rpm-build）。')
    top = work / 'rpm'
    for directory in ('BUILD', 'BUILDROOT', 'RPMS', 'SOURCES', 'SPECS', 'SRPMS'):
        (top / directory).mkdir(parents=True)
    tree = top / 'SOURCES/payload'
    linux_tree(source, tree)
    spec = top / 'SPECS/app.spec'
    spec.write_text(f'''Name: geoemergency-mapping
Version: {version}
Release: 1
Summary: Disaster emergency mapping platform
License: Apache-2.0
BuildArch: noarch
Requires: python3 >= 3.10
AutoReqProv: no
%global __os_install_post %{{nil}}
%description
Docker and Compose are required. GIS services run in linux/amd64 containers.
User configuration and Docker volumes are preserved when uninstalling.
%prep
%build
%install
mkdir -p %{{buildroot}}
cp -a %{{_sourcedir}}/payload/. %{{buildroot}}/
%files
/usr/lib/geoemergency-mapping
/usr/bin/geoemergency-mapping
/usr/share/applications/geoemergency-mapping.desktop
/usr/share/icons/hicolor/scalable/apps/geoemergency-mapping.svg
%license /usr/share/licenses/geoemergency-mapping/LICENSE
''')
    run(['rpmbuild', '-bb', '--define', f'_topdir {top}', str(spec)])
    return Path(shutil.copy2(next((top / 'RPMS').rglob('*.rpm')), output))


def build_windows(work: Path, source: Path, version: str, output: Path) -> Path:
    target = work / f'GeoEmergencyMapping-{version}-Setup.exe'
    if shutil.which('makensis'):
        run(['makensis', f'-DPAYLOAD={source}', f'-DOUTPUT={target}', str(source / 'deploy/windows/setup.nsi')])
    else:
        debian_tool(work, 'apt-get update -qq && apt-get install -y -qq --no-install-recommends nsis '
                    f'&& makensis -DPAYLOAD=/build/product -DOUTPUT=/build/{target.name} /build/product/deploy/windows/setup.nsi')
    return Path(shutil.copy2(target, output))


def build_mac(work: Path, source: Path, version: str, output: Path) -> Path:
    app = work / 'mac/Geo-emergency Mapping.app'
    contents = app / 'Contents'
    shutil.copytree(source, contents / 'Resources/app')
    (contents / 'MacOS').mkdir()
    shutil.copy2(source / 'deploy/macos/launch', contents / 'MacOS/GeoEmergencyMapping')
    with (contents / 'Info.plist').open('wb') as stream:
        plistlib.dump({'CFBundleName': 'Geo-emergency Mapping', 'CFBundleDisplayName': 'Geo-emergency Mapping',
                      'CFBundleIdentifier': 'org.geoemergency.mapping', 'CFBundleVersion': version,
                      'CFBundleShortVersionString': version, 'CFBundlePackageType': 'APPL',
                      'CFBundleExecutable': 'GeoEmergencyMapping', 'LSMinimumSystemVersion': '12.0'}, stream)
    target = output / f'GeoEmergencyMapping-{version}-macOS.app.zip'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in app.rglob('*'):
            archive.write(path, path.relative_to(app.parent))
    # pkgbuild is only available on macOS; generate a real .pkg there, never relabel a zip as pkg.
    if shutil.which('pkgbuild'):
        run(['pkgbuild', '--component', str(app), '--install-location', '/Applications',
             '--identifier', 'org.geoemergency.mapping', '--version', version,
             str(output / f'GeoEmergencyMapping-{version}-macOS.pkg')])
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('platform', choices=['windows', 'deb', 'rpm', 'macos', 'all', 'payload'])
    parser.add_argument('--version', default=json.loads((ROOT / 'frontend/package.json').read_text())['version'])
    args = parser.parse_args()
    if not re.fullmatch(r'\d+\.\d+\.\d+', args.version):
        parser.error('版本必须为数字 major.minor.patch')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    # Keep temporary packaging data within the removable developer directory.
    with tempfile.TemporaryDirectory(prefix='package-', dir=OUTPUT) as temp:
        work = Path(temp)
        source = work / 'product'
        payload(source)
        if args.platform == 'payload':
            path = shutil.make_archive(str(OUTPUT / f'geoemergency-product-{args.version}'), 'gztar', source)
            print(path)
            return
        builders = {'windows': build_windows, 'deb': build_deb, 'rpm': build_rpm, 'macos': build_mac}
        for name in builders if args.platform == 'all' else [args.platform]:
            print(builders[name](work, source, args.version, OUTPUT), flush=True)


if __name__ == '__main__':
    main()
