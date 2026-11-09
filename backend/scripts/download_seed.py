"""Download pinned seed at image build time. Optional BuildKit secret supports private releases."""
import hashlib,json,os,shutil,tarfile,tempfile,time,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlparse

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        new=super().redirect_request(req,fp,code,msg,headers,newurl)
        if new and urlparse(req.full_url).netloc!=urlparse(newurl).netloc:
            new.remove_header('Authorization')
        return new

def fetch(url,target,token='',binary=False):
    headers={'User-Agent':'Geoemercency-Mapping-seed-build','Accept':'application/octet-stream' if binary else 'application/vnd.github+json'}
    if token:headers['Authorization']='Bearer '+token
    opener=urllib.request.build_opener(SafeRedirect())
    for attempt in range(3):
        try:
            with opener.open(urllib.request.Request(url,headers=headers),timeout=120) as response,target.open('wb') as file:shutil.copyfileobj(response,file,1024*1024)
            return
        except (OSError,urllib.error.URLError):
            target.unlink(missing_ok=True)
            if attempt==2:raise
            time.sleep(2**attempt)

def install(archive,root,manifest):
    with archive.open('rb') as file:digest=hashlib.file_digest(file,'sha256').hexdigest()
    if digest!=manifest['sha256']:raise ValueError('种子包 SHA256 不匹配')
    expected={item['path']:item for item in manifest['files']}
    with tarfile.open(archive,'r:gz') as tar:
        members=tar.getmembers()
        if len(members)!=len(expected) or {m.name for m in members}!=set(expected):raise ValueError('种子文件清单不匹配')
        for member in members:
            if not member.isfile() or not (root/member.name).resolve().is_relative_to(root.resolve()) or member.size!=expected[member.name]['bytes']:raise ValueError('种子包条目无效')
        for member in members:
            target=root/member.name;target.parent.mkdir(parents=True,exist_ok=True)
            with tar.extractfile(member) as source,target.open('wb') as out:shutil.copyfileobj(source,out,1024*1024)
            with target.open('rb') as file:digest=hashlib.file_digest(file,'sha256').hexdigest()
            if digest!=expected[member.name]['sha256']:raise ValueError('种子文件校验失败：'+member.name)
    (root/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False))

def main():
    if os.getenv('DOWNLOAD_SEED','true').lower()=='false':return
    manifest=json.loads(Path('/app/seed-manifest.json').read_text());root=Path('/opt/geoemercency-seed');root.mkdir(parents=True,exist_ok=True)
    secret=Path('/run/secrets/github_token');token=secret.read_text().strip() if secret.is_file() else ''
    with tempfile.TemporaryDirectory() as folder:
        work=Path(folder);archive=work/'seed.tar.gz';url=os.getenv('SEED_URL','')
        if url:
            # Custom mirror gets no GitHub credentials.
            fetch(url,archive,binary=True)
        else:
            meta=work/'release.json';repo=manifest['repository'];tag=manifest['version']
            fetch(f'https://api.github.com/repos/{repo}/releases/tags/{tag}',meta,token)
            release=json.loads(meta.read_text());asset=next((a for a in release['assets'] if a['name']==manifest['asset']),None)
            if not asset:raise ValueError('固定版本种子附件不存在')
            fetch(asset['url'],archive,token,binary=True)
        install(archive,root,manifest)
    print('Default seed verified and installed: '+manifest['version'])
if __name__=='__main__':main()
