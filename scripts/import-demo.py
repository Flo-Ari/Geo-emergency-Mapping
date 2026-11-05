"""Import sample through the same protected HTTP endpoint used by the UI."""
import json
import os
from pathlib import Path
import urllib.request
import uuid

root = Path(__file__).resolve().parents[1]
settings = {}
for line in (root / '.env').read_text().splitlines():
    if '=' in line and not line.startswith('#'):
        key, value = line.split('=', 1)
        settings[key] = value
boundary = uuid.uuid4().hex
parts = []
for key, value in {'name': '武汉合成测试点', 'source': '项目自建合成数据 · CC0-1.0 · 非真实设施', 'srid': '4326'}.items():
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="wuhan-demo.geojson"\r\nContent-Type: application/geo+json\r\n\r\n'.encode() + (root / 'data/wuhan-demo.geojson').read_bytes() + b'\r\n')
parts.append(f'--{boundary}--\r\n'.encode())
url = os.environ.get('API_URL', f'http://127.0.0.1:{settings.get("API_PORT", "8008")}')
request = urllib.request.Request(url + '/api/admin/imports', data=b''.join(parts), headers={
    'Content-Type': f'multipart/form-data; boundary={boundary}', 'Authorization': 'Bearer ' + settings['ADMIN_API_TOKEN']})
with urllib.request.urlopen(request, timeout=15) as response:
    print(json.dumps(json.load(response), ensure_ascii=False, indent=2))
