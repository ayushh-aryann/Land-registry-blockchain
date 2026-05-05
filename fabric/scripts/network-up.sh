#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
FABRIC_DIR="$( cd "$SCRIPT_DIR/.." && pwd )"

if [ ! -d "$FABRIC_DIR/crypto-config" ] || [ ! -f "$FABRIC_DIR/channel-artifacts/genesis.block" ]; then
  echo "Crypto/channel artifacts missing. Running generate.sh first..."
  bash "$SCRIPT_DIR/generate.sh"
fi

echo "==> Starting Fabric network..."
docker compose -f "$FABRIC_DIR/docker-compose-fabric.yaml" up -d

echo "==> Waiting 10s for services to settle..."
sleep 10

echo "==> Fabric services:"
docker compose -f "$FABRIC_DIR/docker-compose-fabric.yaml" ps
