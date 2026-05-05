#!/usr/bin/env bash
# Generates Fabric crypto material and channel artifacts using
# fabric-tools:2.5 in a docker container so callers don't need
# the fabric binaries on the host.
set -euo pipefail

# Windows / Git Bash: stop MSYS from rewriting POSIX paths like /work
# into C:\Program Files\Git\work when they're passed to docker run.
export MSYS_NO_PATHCONV=1
export MSYS2_ARG_CONV_EXCL='*'

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
FABRIC_DIR="$( cd "$SCRIPT_DIR/.." && pwd )"

# Convert Git-Bash-style /c/Users/... back to C:/Users/... for docker -v
case "$FABRIC_DIR" in
  /[a-zA-Z]/*)
    drive="${FABRIC_DIR:1:1}"
    rest="${FABRIC_DIR:2}"
    FABRIC_DIR="${drive}:${rest}"
    ;;
esac

cd "$FABRIC_DIR"
mkdir -p crypto-config channel-artifacts

echo "==> Cleaning previous crypto material..."
rm -rf crypto-config/* channel-artifacts/*

echo "==> Generating crypto material with cryptogen..."
docker run --rm \
  -v "$FABRIC_DIR":/work \
  -w /work \
  hyperledger/fabric-tools:2.5 \
  cryptogen generate --config=./crypto-config.yaml --output=./crypto-config

echo "==> Generating genesis block (LandRegistryGenesis)..."
docker run --rm \
  -v "$FABRIC_DIR":/work \
  -w /work \
  -e FABRIC_CFG_PATH=/work \
  hyperledger/fabric-tools:2.5 \
  configtxgen -profile LandRegistryGenesis \
              -channelID system-channel \
              -outputBlock ./channel-artifacts/genesis.block

echo "==> Generating channel transaction (LandChannel -> land-channel)..."
docker run --rm \
  -v "$FABRIC_DIR":/work \
  -w /work \
  -e FABRIC_CFG_PATH=/work \
  hyperledger/fabric-tools:2.5 \
  configtxgen -profile LandChannel \
              -channelID land-channel \
              -outputCreateChannelTx ./channel-artifacts/land-channel.tx

echo "==> Generating anchor peer transactions..."
for ORG in RegistrarMSP GovernmentMSP; do
  docker run --rm \
    -v "$FABRIC_DIR":/work \
    -w /work \
    -e FABRIC_CFG_PATH=/work \
    hyperledger/fabric-tools:2.5 \
    configtxgen -profile LandChannel \
                -channelID land-channel \
                -outputAnchorPeersUpdate ./channel-artifacts/${ORG}_anchors.tx \
                -asOrg "$ORG"
done

echo "==> Crypto + channel artifacts generated."
ls -la "$FABRIC_DIR/crypto-config" "$FABRIC_DIR/channel-artifacts"
