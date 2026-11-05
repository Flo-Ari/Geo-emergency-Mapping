"""Generate local secrets without printing or overwriting them."""
from pathlib import Path
import secrets

path = Path(__file__).resolve().parents[1] / '.env'
content = (path.parent / '.env.example').read_text()
content = content.replace('POSTGRES_PASSWORD=\n', f'POSTGRES_PASSWORD={secrets.token_hex(24)}\n')
content = content.replace('ADMIN_API_TOKEN=\n', f'ADMIN_API_TOKEN={secrets.token_hex(32)}\n')
with path.open('x') as f:
    path.chmod(0o600)
    f.write(content)
print('Created .env (permissions 0600); secrets not printed.')
