# Integrated Blockchain-AI Framework for Secure and Intelligent Land Registration

A five-layer hybrid permissioned blockchain + AI prototype that validates land registration documents BEFORE committing them to the blockchain. The system uses **validate-then-commit** semantics — no record touches the ledger without passing through an AI screening pipeline first.

## Architecture (5 Layers)

```
+------------------------------------------------------------------+
| LAYER 5: PRESENTATION                                            |
|   React + TailwindCSS + recharts (port 3000)                     |
+------------------------------------------------------------------+
| LAYER 4: APPLICATION / API                                       |
|   FastAPI + JWT auth + asyncio orchestrator (port 8000)          |
+------------------------------------------------------------------+
| LAYER 3: AI VALIDATION                                           |
|   XGBoost (fraud) + BERT/spaCy (NLP) + ResNet18/OpenCV (vision)  |
|   SHAP + LIME explainers, weighted decision (tau=0.35)           |
+------------------------------------------------------------------+
| LAYER 2: BLOCKCHAIN                                              |
|   Hyperledger Fabric 2.5 (private ledger, Go chaincode)          |
|   Ethereum (Hardhat) public anchor + Merkle batch (size=5)       |
|   IPFS (Kubo) off-chain document storage                         |
+------------------------------------------------------------------+
| LAYER 1: DATA & PERSISTENCE                                      |
|   PostgreSQL 15 (audit + metadata) + IPFS DHT (deeds/maps)       |
+------------------------------------------------------------------+
```

## Prerequisites

- Docker Desktop 24+ (with Docker Compose v2)
- Go 1.20+ (for chaincode dev only — chaincode runs in container)
- Node.js 18+
- Python 3.10+

## Quick Start

```bash
bash scripts/bootstrap.sh
```

This brings up the Fabric network, deploys the chaincode, starts Hardhat + Ethereum contracts, IPFS, PostgreSQL, the FastAPI backend, and the React frontend in the right order.

When it finishes you should see:
```
System ready at http://localhost:3000
```

## Manual Setup (component by component)

### 1. Hyperledger Fabric

```bash
cd fabric/scripts
bash generate.sh           # cryptogen + configtxgen
bash network-up.sh         # docker-compose up
bash create-channel.sh     # creates land-channel and joins peers
bash deploy-chaincode.sh   # deploys land_registry Go chaincode
```

### 2. Ethereum (Hardhat) + IPFS + Postgres + API + Frontend

```bash
docker compose up -d hardhat ipfs postgres
docker compose exec hardhat npx hardhat run scripts/deploy.js --network localhost
docker compose up -d api frontend
```

### 3. Run Accuracy Evaluation

```bash
python scripts/evaluate_accuracy.py
```

### 4. Run Caliper Benchmarks

```bash
docker compose --profile benchmark run caliper
```

## API Documentation

Base URL: `http://localhost:8000`

### Auth

| Method | Path                  | Body                           |
|--------|-----------------------|--------------------------------|
| POST   | `/api/auth/register`  | `{username, password, role}`   |
| POST   | `/api/auth/login`     | `{username, password}` -> JWT  |

### Land

| Method | Path                       | Description                                |
|--------|----------------------------|--------------------------------------------|
| POST   | `/api/land/submit`         | Full validate-then-commit pipeline         |
| GET    | `/api/land/records`        | List all records (paginated)               |
| GET    | `/api/land/records/{id}`   | Single record detail                       |
| GET    | `/api/land/verify/{id}`    | Public dual-chain verification             |
| GET    | `/api/land/audit`          | Auditor-only full audit log                |

### Validation

| Method | Path                                | Body                                |
|--------|-------------------------------------|-------------------------------------|
| POST   | `/api/validate/fraud-detection`     | tabular features                    |
| POST   | `/api/validate/nlp-analysis`        | `{deed_text, parcel_id, seller, buyer}` |
| POST   | `/api/validate/computer-vision`     | base64 image                        |
| POST   | `/api/validate/combined`            | full multi-modal payload            |
| POST   | `/api/validate/explain`             | model + input -> SHAP/LIME          |

### Fabric

| Method | Path                              | Description                         |
|--------|-----------------------------------|-------------------------------------|
| GET    | `/api/fabric/parcels`             | All parcels from world state        |
| GET    | `/api/fabric/parcel/{id}`         | One parcel from Fabric              |
| GET    | `/api/fabric/parcel/{id}/history` | Full audit trail (GetHistoryForKey) |
| GET    | `/api/fabric/network`             | Peer + orderer status               |

### Health

`GET /health` returns the status of all 5 components:

```json
{
  "fabric":    "ok",
  "ethereum":  "ok",
  "ipfs":      "ok",
  "postgres":  "ok",
  "ai_models": "ok"
}
```

### Example: submit a record

```bash
curl -X POST http://localhost:8000/api/land/submit \
  -H "Authorization: Bearer $JWT" \
  -H "Content-Type: application/json" \
  -d @test_data/records/legitimate_001.json
```

## Fabric Network

| Item             | Value                                       |
|------------------|---------------------------------------------|
| Channel          | `land-channel`                              |
| Chaincode        | `land-registry` (Go, CouchDB state DB)      |
| Orderer          | `orderer.orderer.land-registry.com:7050`    |
| RegistrarOrg     | `peer0,peer1.registrar.land-registry.com`   |
| GovernmentOrg    | `peer0,peer1.government.land-registry.com`  |
| Endorsement      | `OR('RegistrarMSP.peer','GovernmentMSP.peer')` |

### Chaincode functions

- `InitLedger`
- `RegisterParcel(parcelId, ownerDID, location, propertyValue, ipfsCid, riskScore, fabricTxId)`
- `TransferTitle(parcelId, newOwnerDID, riskScore, ipfsCid, ethAnchorTx)`
- `GetParcel(parcelId)`
- `GetAllParcels()`
- `GetParcelHistory(parcelId)` (GetHistoryForKey)
- `QueryParcelsByOwner(ownerDID)` (CouchDB rich query)
- `AnchorEthereumHash(parcelId, ethTxHash, merkleRoot)`

## Expected Metrics Targets

| Metric                                   | Target  |
|------------------------------------------|---------|
| Fabric TPS (`RegisterParcel`)            | > 50    |
| AI validation latency                    | < 2 s   |
| End-to-end pipeline latency              | < 5 s   |
| Fraud-detection accuracy (held-out test) | > 90 %  |

## Troubleshooting

| Symptom                                   | Fix                                                              |
|-------------------------------------------|------------------------------------------------------------------|
| `cryptogen: command not found`            | Use the `fabric-tools:2.5` container; do not run on host         |
| `peer0 unreachable from API container`    | Ensure all services share the `fabric_network` Docker network    |
| `IPFS connection refused`                 | `docker compose logs ipfs` and wait until `Daemon is ready`      |
| AI models slow to load                    | First run trains the models; second run loads from `models/saved`|
| Hardhat contract address not found        | Re-run `npx hardhat run scripts/deploy.js --network localhost`   |
| `chaincode container not running`         | `peer lifecycle chaincode commit` failed - check endorsement     |

## Scaling to Production

- Replace Hardhat with **Ethereum mainnet**, an **L2 (Arbitrum/Base)**, or a **consortium EVM chain** for the public anchor.
- Replace single-node Raft with a **3-node orderer set** and add MSPs for additional organizations (Bank, Notary, Citizen).
- Replace synthetic training data with real **historical land records** (after de-identification) and retrain on a held-out time window.
- Move IPFS to a **pinning service / IPFS Cluster** with redundancy + erasure coding.
- Promote PostgreSQL to a **managed HA cluster** (read replicas, PITR backups).
- Add an **HSM / KMS** for the Ethereum oracle key.

## Repository Layout

See `docker-compose.yml` and individual subdirectories for details.

## License

Prototype — research use only.
