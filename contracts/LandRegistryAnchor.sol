// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title LandRegistryAnchor
/// @notice Anchors batches of Hyperledger Fabric transactions (Merkle root)
///         and per-parcel digests to a public EVM chain. Designed to be
///         called by an authorized "oracle" service that runs after AI
///         validation and Fabric commit.
contract LandRegistryAnchor {
    struct Record {
        bytes32 fabricTxHash;
        bytes32 ipfsCid;
        uint256 riskScore; // scaled x1000 (0.250 -> 250)
        bytes32 merkleRoot;
        address oracle;
        uint256 timestamp;
        bool exists;
    }

    mapping(bytes32 => Record) private records;
    mapping(address => bool) public oracles;
    address public owner;
    uint256 public totalAnchored;

    event Anchored(
        bytes32 indexed parcelId,
        bytes32 fabricTxHash,
        bytes32 merkleRoot,
        uint256 riskScore,
        uint256 timestamp
    );
    event OracleAdded(address indexed oracle);
    event OracleRemoved(address indexed oracle);

    modifier onlyOracle() {
        require(oracles[msg.sender], "Not an authorized oracle");
        _;
    }
    modifier onlyOwner() {
        require(msg.sender == owner, "Not owner");
        _;
    }

    constructor() {
        owner = msg.sender;
        oracles[msg.sender] = true;
        emit OracleAdded(msg.sender);
    }

    function addOracle(address oracle) external onlyOwner {
        oracles[oracle] = true;
        emit OracleAdded(oracle);
    }

    function removeOracle(address oracle) external onlyOwner {
        oracles[oracle] = false;
        emit OracleRemoved(oracle);
    }

    function anchor(
        bytes32 parcelId,
        bytes32 fabricTxHash,
        bytes32 ipfsCid,
        uint256 riskScore,
        bytes32 merkleRoot
    ) external onlyOracle {
        records[parcelId] = Record({
            fabricTxHash: fabricTxHash,
            ipfsCid: ipfsCid,
            riskScore: riskScore,
            merkleRoot: merkleRoot,
            oracle: msg.sender,
            timestamp: block.timestamp,
            exists: true
        });
        totalAnchored += 1;
        emit Anchored(parcelId, fabricTxHash, merkleRoot, riskScore, block.timestamp);
    }

    function getRecord(bytes32 parcelId) external view returns (Record memory) {
        require(records[parcelId].exists, "Record not found");
        return records[parcelId];
    }

    function verify(bytes32 parcelId) external view returns (bool) {
        return records[parcelId].exists;
    }

    function getTotalAnchored() external view returns (uint256) {
        return totalAnchored;
    }
}
