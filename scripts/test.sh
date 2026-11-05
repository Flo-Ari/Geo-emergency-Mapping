#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose --profile test run --build --rm test
# Unit tests and production type/build checks use Node in a container.
docker run --rm -v "$PWD/frontend:/app:z" -w /app node:22-bookworm-slim sh -c 'npm ci && npm test && npm run build'
