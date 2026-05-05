#!/usr/bin/env bash
set -euo pipefail

CHANNEL_NAME="land-channel"
CLI="docker exec cli"

ORDERER_CA="/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/ordererOrganizations/orderer.land-registry.com/orderers/orderer.orderer.land-registry.com/msp/tlscacerts/tlsca.orderer.land-registry.com-cert.pem"

set_registrar() {
  $CLI bash -c "
    export CORE_PEER_LOCALMSPID=RegistrarMSP
    export CORE_PEER_TLS_ROOTCERT_FILE=/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/registrar.land-registry.com/peers/peer0.registrar.land-registry.com/tls/ca.crt
    export CORE_PEER_MSPCONFIGPATH=/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/registrar.land-registry.com/users/Admin@registrar.land-registry.com/msp
    export CORE_PEER_ADDRESS=peer0.registrar.land-registry.com:7051
    $1
  "
}

set_government() {
  $CLI bash -c "
    export CORE_PEER_LOCALMSPID=GovernmentMSP
    export CORE_PEER_TLS_ROOTCERT_FILE=/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/government.land-registry.com/peers/peer0.government.land-registry.com/tls/ca.crt
    export CORE_PEER_MSPCONFIGPATH=/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/government.land-registry.com/users/Admin@government.land-registry.com/msp
    export CORE_PEER_ADDRESS=peer0.government.land-registry.com:9051
    $1
  "
}

echo "==> Creating channel $CHANNEL_NAME..."
set_registrar "peer channel create -o orderer.orderer.land-registry.com:7050 \
  -c $CHANNEL_NAME \
  -f ./channel-artifacts/land-channel.tx \
  --tls --cafile $ORDERER_CA \
  --outputBlock ./channel-artifacts/${CHANNEL_NAME}.block"

echo "==> Joining peer0.registrar..."
set_registrar "peer channel join -b ./channel-artifacts/${CHANNEL_NAME}.block"

echo "==> Joining peer1.registrar..."
$CLI bash -c "
  export CORE_PEER_LOCALMSPID=RegistrarMSP
  export CORE_PEER_TLS_ROOTCERT_FILE=/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/registrar.land-registry.com/peers/peer1.registrar.land-registry.com/tls/ca.crt
  export CORE_PEER_MSPCONFIGPATH=/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/registrar.land-registry.com/users/Admin@registrar.land-registry.com/msp
  export CORE_PEER_ADDRESS=peer1.registrar.land-registry.com:8051
  peer channel join -b ./channel-artifacts/${CHANNEL_NAME}.block
"

echo "==> Joining peer0.government..."
set_government "peer channel join -b ./channel-artifacts/${CHANNEL_NAME}.block"

echo "==> Joining peer1.government..."
$CLI bash -c "
  export CORE_PEER_LOCALMSPID=GovernmentMSP
  export CORE_PEER_TLS_ROOTCERT_FILE=/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/government.land-registry.com/peers/peer1.government.land-registry.com/tls/ca.crt
  export CORE_PEER_MSPCONFIGPATH=/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/government.land-registry.com/users/Admin@government.land-registry.com/msp
  export CORE_PEER_ADDRESS=peer1.government.land-registry.com:10051
  peer channel join -b ./channel-artifacts/${CHANNEL_NAME}.block
"

echo "==> Updating anchor peers..."
set_registrar "peer channel update -o orderer.orderer.land-registry.com:7050 \
  -c $CHANNEL_NAME \
  -f ./channel-artifacts/RegistrarMSP_anchors.tx \
  --tls --cafile $ORDERER_CA"

set_government "peer channel update -o orderer.orderer.land-registry.com:7050 \
  -c $CHANNEL_NAME \
  -f ./channel-artifacts/GovernmentMSP_anchors.tx \
  --tls --cafile $ORDERER_CA"

echo "==> Channel $CHANNEL_NAME created and joined by all 4 peers."
