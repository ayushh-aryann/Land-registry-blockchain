#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
FABRIC_DIR="$( cd "$SCRIPT_DIR/.." && pwd )"

echo "==> Bringing Fabric network down..."
docker compose -f "$FABRIC_DIR/docker-compose-fabric.yaml" down -v

echo "==> Removing dev-* chaincode containers..."
docker ps -aq --filter "name=dev-peer" | xargs -r docker rm -f
docker images -q "dev-peer*" | xargs -r docker rmi -f

echo "==> Done."
