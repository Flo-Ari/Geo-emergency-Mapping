#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s files_for_dev/tests -v
compose=(docker compose --env-file .env -f files_for_dev/docker-compose.test.yml)
trap '"${compose[@]}" down' EXIT
"${compose[@]}" run --build --rm test
node files_for_dev/scripts/frontend.mjs test
npm --prefix frontend run build
node files_for_dev/scripts/frontend.mjs assets
