"""Cross-platform product launcher. Uses only Python's standard library."""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
APP = 'GeoEmergencyMapping'


def state_directory(root: Path = ROOT) -> Path:
    if not (root / 'deploy/installed').exists():
        return root
    if sys.platform == 'win32':
        return Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData/Local')) / APP / 'state'
    if sys.platform == 'darwin':
        return Path.home() / 'Library/Application Support' / APP
    return Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share')) / 'geo-emergency-mapping'


def settings(path: Path) -> dict[str, str]:
    result = {}
    if path.is_file():
        for line in path.read_text(encoding='utf-8').splitlines():
            key, sep, value = line.partition('=')
            if sep and not key.lstrip().startswith('#'):
                value = value.strip()
                quoted = re.fullmatch(r'''(['"])((?:\\.|.)*?)\1\s*(?:#.*)?''', value)
                if quoted:
                    quote, value = quoted.groups()
                    # Quoted hashes are data; only comments after the closing quote are removed.
                    escapes = {"'": "'"} if quote == "'" else {'n': '\n', 'r': '\r', 't': '\t', '"': '"', '\\': '\\'}
                    value = re.sub(r'\\(.)', lambda match: escapes.get(match[1], match[0]), value)
                elif not value.startswith(('"', "'")):
                    # Compose treats # as a comment only when separated by whitespace.
                    value = re.sub(r'\s+#.*$', '', value).rstrip()
                result[key.strip().removeprefix('export ')] = value
    return result


def initialize(root: Path, state: Path) -> Path:
    """Never replace existing configuration or rotate its database password."""
    state.mkdir(parents=True, exist_ok=True)
    path = state / '.env'
    if not path.exists():
        content = (root / '.env.example').read_text(encoding='utf-8')
        content = content.replace('POSTGRES_PASSWORD=\n', f'POSTGRES_PASSWORD={secrets.token_hex(24)}\n')
        content = content.replace('ADMIN_API_TOKEN=\n', f'ADMIN_API_TOKEN={secrets.token_hex(32)}\n')
        source = state / 'data/geofetch_download'
        # Single quotes keep spaces, Windows drive separators and $ literal in dotenv.
        if "'" in str(source) or '\n' in str(source):
            raise ValueError('配置目录不能包含单引号或换行符。请使用 --state-dir 指定其他目录。')
        content = content.replace('GEOFETCH_SOURCES=./data/geofetch_download',
                                  f"GEOFETCH_SOURCES='{source.as_posix()}'")
        content = content.replace('RUNTIME_DATA_ROOT=./data/geofetch', f"RUNTIME_DATA_ROOT='{(state / 'data/geofetch').as_posix()}'")
        content = content.replace('APP_UID=1000', f"APP_UID={os.getuid() if hasattr(os, 'getuid') else 1000}")
        content = content.replace('APP_GID=1000', f"APP_GID={os.getgid() if hasattr(os, 'getgid') else 1000}")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as stream:
            stream.write(content)
    config = settings(path)
    # Upgrade older installed configurations without rotating or replacing any existing value.
    additions = {}
    if 'RUNTIME_DATA_ROOT' not in config:
        runtime = (state / 'data/geofetch').as_posix()
        if "'" in runtime or '\n' in runtime:
            raise ValueError('配置目录不能包含单引号或换行符。')
        additions['RUNTIME_DATA_ROOT'] = f"'{runtime}'"
    for key, value in (('APP_UID', os.getuid() if hasattr(os, 'getuid') else 1000),
                       ('APP_GID', os.getgid() if hasattr(os, 'getgid') else 1000)):
        if key not in config:
            additions[key] = str(value)
    if additions:
        with path.open('a', encoding='utf-8') as stream:
            stream.write('\n' + ''.join(f'{key}={value}\n' for key, value in additions.items()))
        config = settings(path)
    source = Path(config.get('GEOFETCH_SOURCES', './data/geofetch_download'))
    if not source.is_absolute():
        source = root / source
    for name in ('boundaries', 'landcover', 'euluc'):
        (source / name).mkdir(parents=True, exist_ok=True)
    runtime_directory(root, config).mkdir(parents=True, exist_ok=True)
    return path


def runtime_directory(root: Path, config: dict[str, str]) -> Path:
    path = Path(os.environ.get('RUNTIME_DATA_ROOT', config.get('RUNTIME_DATA_ROOT', './data/geofetch')))
    return (path if path.is_absolute() else root / path).resolve()


def compose_command(root: Path, state: Path) -> list[str]:
    command = ['docker', 'compose', '--project-directory', str(root), '--env-file', str(state / '.env'),
               '-f', str(root / 'docker-compose.yml')]
    # A checkout keeps its historical geoinsight volumes. Packaged installs get stable isolation.
    if state.resolve() != root.resolve():
        suffix = hashlib.sha256(str(state.resolve()).encode()).hexdigest()[:10]
        command += ['--project-name', f'geoemergency-{suffix}']
    return command


def build_environment(config: dict[str, str]) -> dict[str, str]:
    env = os.environ.copy()
    if not env.get('GITHUB_TOKEN'):
        gh = shutil.which('gh')
        local = Path.home() / '.local/bin/gh'
        if not gh and local.is_file():
            gh = str(local)
        if gh:
            try:
                env['GITHUB_TOKEN'] = subprocess.check_output(
                    [gh, 'auth', 'token'], text=True, stderr=subprocess.DEVNULL, timeout=15).strip()
            except (OSError, subprocess.SubprocessError):
                pass
    if (env.get('DOWNLOAD_SEED', config.get('DOWNLOAD_SEED', 'true')).lower() != 'false'
            and not env.get('GITHUB_TOKEN') and not env.get('SEED_URL', config.get('SEED_URL'))):
        raise ValueError('默认种子为私有附件：请先执行 gh auth login，或设置 GITHUB_TOKEN / SEED_URL。')
    return env


def doctor() -> None:
    if not shutil.which('docker'):
        raise ValueError('未找到 Docker。Windows/macOS 请安装 Docker Desktop；Linux 请安装 Docker Engine 和 Compose 插件。')
    result = subprocess.run(['docker', 'info', '--format', '{{.OSType}}'], text=True,
                            capture_output=True, timeout=30)
    if result.returncode or result.stdout.strip() != 'linux':
        raise ValueError('Docker Linux 引擎未就绪。请启动 Docker 并检查当前用户权限；Windows 请切换到 Linux containers。')
    subprocess.run(['docker', 'compose', 'version'], check=True, timeout=15)
    help_text = subprocess.check_output(['docker', 'compose', 'up', '--help'], text=True, timeout=15)
    if '--wait-timeout' not in help_text:
        raise ValueError('Compose 版本过旧，请更新 Docker Compose 插件（需要 up --wait-timeout）。')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Geo-emergency Mapping 部署管理（数据卷始终保留）')
    parser.add_argument('--state-dir', type=Path, help='配置和本地输入数据目录；同一安装请始终使用相同目录')
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--no-build', action='store_true', help='仅使用已构建镜像启动')
    parser.add_argument('command', choices=['init', 'doctor', 'build', 'start', 'stop', 'status', 'logs', 'open', 'migrate-data'])
    args = parser.parse_args(argv)
    state = (args.state_dir or state_directory()).expanduser().resolve()
    try:
        if args.command == 'doctor':
            doctor()
            return 0
        if args.command not in ('init', 'build', 'start', 'migrate-data') and not (state / '.env').is_file():
            raise ValueError('此目录尚未初始化，请先运行 init 或 start。')
        config = settings(initialize(ROOT, state)) if args.command in ('init', 'build', 'start', 'migrate-data') else settings(state / '.env')
        if args.command == 'init':
            print(f'配置就绪：{state / ".env"}（已有配置未覆盖）')
            return 0
        port = os.environ.get('WEB_PORT', config.get('WEB_PORT', '8088'))
        if not port.isdecimal() or not 1 <= int(port) <= 65535:
            raise ValueError('WEB_PORT 必须是 1–65535 的整数。')
        url = f'http://localhost:{port}'
        if args.command == 'open':
            webbrowser.open(url)
            return 0
        doctor()
        base = compose_command(ROOT, state)
        subprocess.run(base + ['config', '--quiet'], cwd=ROOT, check=True)
        if args.command in ('start', 'migrate-data'):
            from runtime_data import check_migration, migrate
            destination = runtime_directory(ROOT, config)
            if args.command == 'migrate-data':
                migrate(base, destination, int(config.get('APP_UID', '1000')), int(config.get('APP_GID', '1000')))
                return 0
            if check_migration(base, destination):
                raise ValueError('检测到旧 geofetchdata 数据卷。请先运行 migrate-data，再启动新版本；不要删除旧卷。')
        if args.command == 'build' or (args.command == 'start' and not args.no_build):
            subprocess.run(base + ['build', 'api', 'web'], cwd=ROOT, env=build_environment(config), check=True)
        if args.command == 'start':
            subprocess.run(base + ['up', '-d', '--no-build', '--wait', '--wait-timeout', '180'], cwd=ROOT, check=True)
            print(f'工作台：{url}\n配置目录：{state}')
            if not args.no_browser:
                webbrowser.open(url)
        elif args.command in ('stop', 'status', 'logs'):
            action = {'stop': ['stop'], 'status': ['ps'], 'logs': ['logs', '--tail', '100', '-f']}[args.command]
            subprocess.run(base + action, cwd=ROOT, check=True)
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        # Never include environment values or subprocess captured output (could contain credentials).
        print(f'部署未完成：{exc}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
