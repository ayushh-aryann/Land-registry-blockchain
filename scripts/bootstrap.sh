#!/usr/bin/env bash
# End-to-end bring-up.
#   1. Generate Fabric crypto materials
#   2. Start Fabric network
#   3. Create channel + join peers
#   4. Deploy Go chaincode
#   5. Start Hardhat + deploy Solidity contracts
#   6. Start IPFS, Postgres, FastAPI, frontend
#   7. Generate test data
set -euo pipefail

ROOT="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." && pwd )"
cd "$ROOT"

step() { echo -e "\n==> $1"; }

step "1/9 Generating Fabric crypto + channel artifacts"
bash fabric/scripts/generate.sh

step "2/9 Starting Fabric network"
bash fabric/scripts/network-up.sh

step "3/9 Creating channel + joining peers"
bash fabric/scripts/create-channel.sh

step "4/9 Deploying Go chaincode (this may take a few minutes the first time)"
bash fabric/scripts/deploy-chaincode.sh

step "5/9 Building + starting Hardhat (Ethereum) + IPFS + Postgres + API + Frontend"
docker compose up -d --build hardhat ipfs postgres

# Wait for hardhat
echo "Waiting for hardhat..."
for i in {1..30}; do
  if docker logs hardhat 2>&1 | grep -q "Started HTTP" ; then
    break
  fi
  sleep 1
done

step "6/9 Compiling + deploying Solidity contracts"
docker compose exec -T hardhat sh -c "npx hardhat compile && npx hardhat run scripts/deploy.js --network localhost"

step "7/9 Starting backend API + frontend"
docker compose up -d --build api frontend

step "8/9 Waiting for API health..."
for i in {1..40}; do
  if curl -sf http://localhost:8000/health >/dev/null; then
    break
  fi
  sleep 2
done
curl -s http://localhost:8000/health | head -c 600 || true

step "9/9 Generating synthetic test data"
python "$ROOT/scripts/generate_test_data.py" || pip install -q pillow numpy && python "$ROOT/scripts/generate_test_data.py"

echo ""
echo "=================================================="
echo " System ready at http://localhost:3000"
echo "    API docs:        http://localhost:8000/docs"
echo "    Public verify:   http://localhost:3000/verify"
echo "    Hardhat RPC:     http://localhost:8545"
echo "    IPFS gateway:    http://localhost:8080"
echo "=================================================="
