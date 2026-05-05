// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "./AccessControl.sol";

/// @title LandRegistry
/// @notice Lightweight on-chain mirror used by the public verification page.
///         The authoritative ledger is Hyperledger Fabric; this contract
///         exposes a view-only summary for cross-chain proof-of-existence.
contract LandRegistry is AccessControl {
    struct PublicParcel {
        bytes32 parcelId;
        bytes32 ownerDID;
        uint256 propertyValue;
        uint256 riskScore; // x1000
        bytes32 ipfsCid;
        bytes32 fabricTxHash;
        uint256 createdAt;
        uint8   status;    // 0=available, 1=pending, 2=transferred
        bool    exists;
    }

    mapping(bytes32 => PublicParcel) private parcels;
    bytes32[] private allParcelIds;

    event ParcelMirrored(bytes32 indexed parcelId, bytes32 ownerDID, uint256 timestamp);
    event ParcelTransferred(bytes32 indexed parcelId, bytes32 newOwnerDID, uint256 timestamp);

    function mirror(
        bytes32 parcelId,
        bytes32 ownerDID,
        uint256 propertyValue,
        uint256 riskScore,
        bytes32 ipfsCid,
        bytes32 fabricTxHash
    ) external onlyRole(REGISTRAR_ROLE) {
        require(!parcels[parcelId].exists, "Already mirrored");
        parcels[parcelId] = PublicParcel({
            parcelId: parcelId,
            ownerDID: ownerDID,
            propertyValue: propertyValue,
            riskScore: riskScore,
            ipfsCid: ipfsCid,
            fabricTxHash: fabricTxHash,
            createdAt: block.timestamp,
            status: 0,
            exists: true
        });
        allParcelIds.push(parcelId);
        emit ParcelMirrored(parcelId, ownerDID, block.timestamp);
    }

    function recordTransfer(
        bytes32 parcelId,
        bytes32 newOwnerDID
    ) external onlyRole(REGISTRAR_ROLE) {
        require(parcels[parcelId].exists, "Parcel not found");
        parcels[parcelId].ownerDID = newOwnerDID;
        parcels[parcelId].status = 2;
        emit ParcelTransferred(parcelId, newOwnerDID, block.timestamp);
    }

    function getParcel(bytes32 parcelId) external view returns (PublicParcel memory) {
        require(parcels[parcelId].exists, "Parcel not found");
        return parcels[parcelId];
    }

    function getAllIds() external view returns (bytes32[] memory) {
        return allParcelIds;
    }

    function totalParcels() external view returns (uint256) {
        return allParcelIds.length;
    }
}
