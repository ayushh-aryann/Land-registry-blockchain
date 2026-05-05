#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_DIR="$( cd "$SCRIPT_DIR/.." && pwd )"

mkdir -p "$PROJECT_DIR/results"

echo "==> Running Caliper benchmark via Docker compose profile..."
docker compose -f "$PROJECT_DIR/docker-compose.yml" --profile benchmark run --rm caliper

echo "==> Done. HTML report at $PROJECT_DIR/results/caliper-report.html"
ls -la "$PROJECT_DIR/results"
