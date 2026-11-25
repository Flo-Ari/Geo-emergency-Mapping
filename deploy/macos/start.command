#!/bin/sh
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
BASE=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
if ! command -v python3 >/dev/null 2>&1; then
  echo 'Install Python 3.10+ and Docker Desktop, then start this application again.'
  exit 1
fi
python3 "$BASE/deploy/manage.py" start
