"""Fabric client.

Uses subprocess calls to the `cli` Fabric tools container, which is more
reliable than fabric-sdk-python on Python 3.11+. Crypto materials are
mounted into the same Docker network so the CLI can endorse against
peer0.registrar AND peer0.government.

If `FABRIC_DRY_RUN=1` is set the client returns synthetic transaction
IDs - this lets us run the rest of the pipeline (and Caliper-style
unit tests) without bringing the full Fabric network up.
"""
from __future__ import annotations

import json
import logging
import os
import shlex
import subprocess
import time
import uuid
from typing import Any, Dict, List, Optional

log = logging.getLogger("fabric_client")

CHANNEL    = os.environ.get("FABRIC_CHANNEL", "land-channel")
CC_NAME    = os.environ.get("FABRIC_CHAINCODE", "land-registry")
CLI_NAME   = os.environ.get("FABRIC_CLI", "cli")
DRY_RUN    = os.environ.get("FABRIC_DRY_RUN", "0") == "1"

ORDERER    = "orderer.orderer.land-registry.com:7050"
ORDERER_CA = ("/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/"
              "ordererOrganizations/orderer.land-registry.com/orderers/"
              "orderer.orderer.land-registry.com/msp/tlscacerts/"
              "tlsca.orderer.land-registry.com-cert.pem")

_PEER0_REG_TLS = ("/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/"
                  "peerOrganizations/registrar.land-registry.com/peers/"
                  "peer0.registrar.land-registry.com/tls/ca.crt")
_PEER0_GOV_TLS = ("/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/"
                  "peerOrganizations/government.land-registry.com/peers/"
                  "peer0.government.land-registry.com/tls/ca.crt")


class FabricError(RuntimeError):
    pass


class FabricClient:
    def __init__(self):
        self.in_memory: Dict[str, Dict[str, Any]] = {}  # used in dry-run mode

    # -------- internal --------
    def _docker_exec(self, cmd: str, timeout: int = 60) -> str:
        full = f"docker exec {CLI_NAME} bash -c {shlex.quote(cmd)}"
        log.debug("FABRIC EXEC: %s", full)
        proc = subprocess.run(
            full, shell=True, capture_output=True, text=True, timeout=timeout
        )
        if proc.returncode != 0:
            raise FabricError(f"fabric cli failed: {proc.stderr.strip() or proc.stdout.strip()}")
        return proc.stdout.strip()

    def _set_env(self, org: str = "registrar") -> str:
        domain = "registrar.land-registry.com" if org == "registrar" else "government.land-registry.com"
        port   = 7051 if org == "registrar" else 9051
        msp    = "RegistrarMSP" if org == "registrar" else "GovernmentMSP"
        return (
            f"export CORE_PEER_LOCALMSPID={msp} && "
            f"export CORE_PEER_TLS_ROOTCERT_FILE=/opt/gopath/src/github.com/hyperledger/fabric/peer/"
            f"crypto/peerOrganizations/{domain}/peers/peer0.{domain}/tls/ca.crt && "
            f"export CORE_PEER_MSPCONFIGPATH=/opt/gopath/src/github.com/hyperledger/fabric/peer/"
            f"crypto/peerOrganizations/{domain}/users/Admin@{domain}/msp && "
            f"export CORE_PEER_ADDRESS=peer0.{domain}:{port}"
        )

    # -------- public --------
    def invoke_chaincode(self, function: str, args: List[str], timeout: int = 60) -> str:
        if DRY_RUN:
            tx = "0x" + uuid.uuid4().hex
            if function == "RegisterParcel" and len(args) >= 1:
                pid = args[0]
                self.in_memory[pid] = {
                    "parcelId": pid, "ownerDID": args[1] if len(args) > 1 else "",
                    "location": args[2] if len(args) > 2 else "",
                    "propertyValue": float(args[3]) if len(args) > 3 else 0.0,
                    "ipfsCid": args[4] if len(args) > 4 else "",
                    "riskScore": float(args[5]) if len(args) > 5 else 0.0,
                    "fabricTxId": tx,
                    "status": "available",
                    "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }
            return tx

        args_json = json.dumps({"function": function, "Args": args})
        cmd = (
            f"{self._set_env('registrar')} && "
            f"peer chaincode invoke -o {ORDERER} --tls --cafile {ORDERER_CA} "
            f"-C {CHANNEL} -n {CC_NAME} "
            f"--peerAddresses peer0.registrar.land-registry.com:7051 "
            f"--tlsRootCertFiles {_PEER0_REG_TLS} "
            f"--peerAddresses peer0.government.land-registry.com:9051 "
            f"--tlsRootCertFiles {_PEER0_GOV_TLS} "
            f"-c {shlex.quote(args_json)}"
        )
        out = self._docker_exec(cmd, timeout=timeout)
        # Fabric CLI prints "txid: <hex>" or "Chaincode invoke successful." with txid in stderr;
        # we re-query with peer chaincode query if needed.
        for line in out.splitlines():
            for tok in line.replace(",", " ").split():
                if len(tok) == 64 and all(c in "0123456789abcdef" for c in tok):
                    return tok
        return out

    def query_chaincode(self, function: str, args: List[str], timeout: int = 30) -> Any:
        if DRY_RUN:
            if function == "GetParcel" and args:
                return self.in_memory.get(args[0], {})
            if function == "GetAllParcels":
                return list(self.in_memory.values())
            if function == "GetParcelHistory" and args:
                pid = args[0]
                if pid in self.in_memory:
                    return [{"txId": self.in_memory[pid].get("fabricTxId", ""),
                             "timestamp": self.in_memory[pid].get("createdAt", ""),
                             "isDelete": False,
                             "value": self.in_memory[pid]}]
                return []
            if function == "QueryParcelsByOwner" and args:
                return [v for v in self.in_memory.values() if v.get("ownerDID") == args[0]]
            return None

        args_json = json.dumps({"function": function, "Args": args})
        cmd = (
            f"{self._set_env('registrar')} && "
            f"peer chaincode query -C {CHANNEL} -n {CC_NAME} "
            f"-c {shlex.quote(args_json)}"
        )
        out = self._docker_exec(cmd, timeout=timeout)
        try:
            return json.loads(out)
        except json.JSONDecodeError:
            return out

    def get_transaction_history(self, parcel_id: str) -> List[Dict[str, Any]]:
        return self.query_chaincode("GetParcelHistory", [parcel_id]) or []

    def get_all_parcels(self) -> List[Dict[str, Any]]:
        return self.query_chaincode("GetAllParcels", []) or []

    def network_status(self) -> Dict[str, Any]:
        if DRY_RUN:
            return {"mode": "dry-run", "peers": [], "orderers": []}
        try:
            ps = subprocess.run(
                "docker ps --format '{{.Names}}|{{.Status}}'",
                shell=True, capture_output=True, text=True, timeout=10,
            )
            peers, orderers, cas = [], [], []
            for line in ps.stdout.splitlines():
                name, _, status = line.partition("|")
                if "peer" in name and "land-registry.com" in name:
                    peers.append({"name": name, "status": status})
                elif "orderer" in name:
                    orderers.append({"name": name, "status": status})
                elif name.startswith("ca."):
                    cas.append({"name": name, "status": status})
            return {"peers": peers, "orderers": orderers, "cas": cas, "channel": CHANNEL,
                    "chaincode": CC_NAME}
        except Exception as e:
            return {"error": str(e)}


# Module-level singleton
_client: Optional[FabricClient] = None


def get_client() -> FabricClient:
    global _client
    if _client is None:
        _client = FabricClient()
    return _client
