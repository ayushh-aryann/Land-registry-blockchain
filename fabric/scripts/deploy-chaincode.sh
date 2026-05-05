#!/usr/bin/env bash
set -euo pipefail

CC_NAME="land-registry"
CC_VERSION="1.0"
CC_SEQUENCE="1"
CC_LANG="golang"
CC_SRC="/opt/gopath/src/github.com/chaincode/land-registry"
CHANNEL="land-channel"
CLI="docker exec cli"
ORDERER_CA="/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/ordererOrganizations/orderer.land-registry.com/orderers/orderer.orderer.land-registry.com/msp/tlscacerts/tlsca.orderer.land-registry.com-cert.pem"

# Endorsement policy: at least one peer from each org
ENDORSE="OR('RegistrarMSP.peer','GovernmentMSP.peer')"

set_peer() {
  # $1 = registrar|government, $2 = peer0|peer1
  case "$1" in
    registrar)
      MSP=RegistrarMSP
      DOMAIN=registrar.land-registry.com
      [ "$2" = "peer0" ] && PORT=7051 || PORT=8051
      ;;
    government)
      MSP=GovernmentMSP
      DOMAIN=government.land-registry.com
      [ "$2" = "peer0" ] && PORT=9051 || PORT=10051
      ;;
  esac
  echo "
    export CORE_PEER_LOCALMSPID=$MSP
    export CORE_PEER_TLS_ROOTCERT_FILE=/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/$DOMAIN/peers/$2.$DOMAIN/tls/ca.crt
    export CORE_PEER_MSPCONFIGPATH=/opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/$DOMAIN/users/Admin@$DOMAIN/msp
    export CORE_PEER_ADDRESS=$2.$DOMAIN:$PORT
  "
}

echo "==> Vendoring Go modules..."
$CLI bash -c "cd $CC_SRC && GO111MODULE=on go mod vendor || go mod tidy"

echo "==> Packaging chaincode..."
$CLI bash -c "
  $(set_peer registrar peer0)
  peer lifecycle chaincode package ${CC_NAME}.tar.gz \
    --path $CC_SRC --lang $CC_LANG --label ${CC_NAME}_${CC_VERSION}
"

for ORG in registrar government; do
  for P in peer0 peer1; do
    echo "==> Installing chaincode on $P.$ORG..."
    $CLI bash -c "$(set_peer $ORG $P) && peer lifecycle chaincode install ${CC_NAME}.tar.gz"
  done
done

echo "==> Querying installed chaincode (registrar/peer0)..."
PACKAGE_ID=$($CLI bash -c "
  $(set_peer registrar peer0)
  peer lifecycle chaincode queryinstalled
" | awk -F'[, ]' "/${CC_NAME}_${CC_VERSION}/ {print \$3}" | head -n1)

if [ -z "$PACKAGE_ID" ]; then
  echo "ERROR: could not determine chaincode package ID"
  exit 1
fi
echo "Package ID: $PACKAGE_ID"

for ORG in registrar government; do
  echo "==> Approving for $ORG..."
  $CLI bash -c "
    $(set_peer $ORG peer0)
    peer lifecycle chaincode approveformyorg \
      -o orderer.orderer.land-registry.com:7050 \
      --tls --cafile $ORDERER_CA \
      --channelID $CHANNEL \
      --name $CC_NAME --version $CC_VERSION \
      --sequence $CC_SEQUENCE \
      --signature-policy \"$ENDORSE\" \
      --package-id $PACKAGE_ID
  "
done

echo "==> Checking commit readiness..."
$CLI bash -c "
  $(set_peer registrar peer0)
  peer lifecycle chaincode checkcommitreadiness \
    --channelID $CHANNEL --name $CC_NAME --version $CC_VERSION \
    --sequence $CC_SEQUENCE \
    --signature-policy \"$ENDORSE\" \
    --output json
"

echo "==> Committing chaincode..."
$CLI bash -c "
  $(set_peer registrar peer0)
  peer lifecycle chaincode commit \
    -o orderer.orderer.land-registry.com:7050 \
    --tls --cafile $ORDERER_CA \
    --channelID $CHANNEL --name $CC_NAME --version $CC_VERSION \
    --sequence $CC_SEQUENCE \
    --signature-policy \"$ENDORSE\" \
    --peerAddresses peer0.registrar.land-registry.com:7051 \
    --tlsRootCertFiles /opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/registrar.land-registry.com/peers/peer0.registrar.land-registry.com/tls/ca.crt \
    --peerAddresses peer0.government.land-registry.com:9051 \
    --tlsRootCertFiles /opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/government.land-registry.com/peers/peer0.government.land-registry.com/tls/ca.crt
"

echo "==> Invoking InitLedger..."
$CLI bash -c "
  $(set_peer registrar peer0)
  peer chaincode invoke \
    -o orderer.orderer.land-registry.com:7050 \
    --tls --cafile $ORDERER_CA \
    -C $CHANNEL -n $CC_NAME \
    --peerAddresses peer0.registrar.land-registry.com:7051 \
    --tlsRootCertFiles /opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/registrar.land-registry.com/peers/peer0.registrar.land-registry.com/tls/ca.crt \
    --peerAddresses peer0.government.land-registry.com:9051 \
    --tlsRootCertFiles /opt/gopath/src/github.com/hyperledger/fabric/peer/crypto/peerOrganizations/government.land-registry.com/peers/peer0.government.land-registry.com/tls/ca.crt \
    -c '{\"function\":\"InitLedger\",\"Args\":[]}'
"

echo "==> Chaincode $CC_NAME deployed to channel $CHANNEL successfully."
