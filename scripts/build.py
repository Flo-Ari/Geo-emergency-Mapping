"""Build API and web; pass private-release credentials only as a BuildKit secret."""
import os,shutil,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1];env=os.environ.copy()
if not env.get('GITHUB_TOKEN'):
    gh=shutil.which('gh') or str(Path.home()/'.local/bin/gh')
    try:env['GITHUB_TOKEN']=subprocess.check_output([gh,'auth','token'],text=True,stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):env['GITHUB_TOKEN']=''
settings={}
if (root/'.env').is_file():
    settings=dict(line.split('=',1) for line in (root/'.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
if not env['GITHUB_TOKEN'] and not env.get('SEED_URL',settings.get('SEED_URL','')) and env.get('DOWNLOAD_SEED',settings.get('DOWNLOAD_SEED','true')).lower()!='false':
    raise SystemExit('私有种子需要 GitHub 登录：请先执行 gh auth login，或设置 SEED_URL 指向相同校验值的种子镜像。')
raise SystemExit(subprocess.call(['docker','compose','build','api','web'],cwd=root,env=env))
