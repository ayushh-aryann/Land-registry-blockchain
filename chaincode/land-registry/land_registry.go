package main

import (
	"encoding/json"
	"fmt"
	"time"

	"github.com/hyperledger/fabric-contract-api-go/contractapi"
)

type SmartContract struct {
	contractapi.Contract
}

type Parcel struct {
	DocType          string   `json:"docType"`
	ParcelID         string   `json:"parcelId"`
	OwnerDID         string   `json:"ownerDID"`
	Location         string   `json:"location"`
	PropertyValue    float64  `json:"propertyValue"`
	Status           string   `json:"status"`
	IPFSCid          string   `json:"ipfsCid"`
	RiskScore        float64  `json:"riskScore"`
	EthAnchorTx      string   `json:"ethAnchorTx"`
	MerkleRoot       string   `json:"merkleRoot"`
	CreatedAt        string   `json:"createdAt"`
	UpdatedAt        string   `json:"updatedAt"`
	OwnershipHistory []string `json:"ownershipHistory"`
}

type HistoricalEntry struct {
	TxId      string  `json:"txId"`
	Timestamp string  `json:"timestamp"`
	IsDelete  bool    `json:"isDelete"`
	Value     *Parcel `json:"value,omitempty"`
}

func (s *SmartContract) InitLedger(ctx contractapi.TransactionContextInterface) error {
	now := time.Now().UTC().Format(time.RFC3339)
	parcels := []Parcel{
		{
			DocType: "parcel", ParcelID: "PARCEL001", OwnerDID: "did:landreg:owner001",
			Location: "Mumbai, Maharashtra, India", PropertyValue: 12500000.00, Status: "available",
			IPFSCid: "QmInitParcel001", RiskScore: 0.05, EthAnchorTx: "", MerkleRoot: "",
			CreatedAt: now, UpdatedAt: now, OwnershipHistory: []string{"did:landreg:owner001"},
		},
		{
			DocType: "parcel", ParcelID: "PARCEL002", OwnerDID: "did:landreg:owner002",
			Location: "Bengaluru, Karnataka, India", PropertyValue: 8750000.00, Status: "available",
			IPFSCid: "QmInitParcel002", RiskScore: 0.08, EthAnchorTx: "", MerkleRoot: "",
			CreatedAt: now, UpdatedAt: now, OwnershipHistory: []string{"did:landreg:owner002"},
		},
		{
			DocType: "parcel", ParcelID: "PARCEL003", OwnerDID: "did:landreg:owner003",
			Location: "Delhi NCR, India", PropertyValue: 18900000.00, Status: "available",
			IPFSCid: "QmInitParcel003", RiskScore: 0.12, EthAnchorTx: "", MerkleRoot: "",
			CreatedAt: now, UpdatedAt: now, OwnershipHistory: []string{"did:landreg:owner003"},
		},
	}
	for _, p := range parcels {
		buf, err := json.Marshal(p)
		if err != nil {
			return err
		}
		if err := ctx.GetStub().PutState(p.ParcelID, buf); err != nil {
			return fmt.Errorf("PutState failed: %v", err)
		}
	}
	return nil
}

func (s *SmartContract) RegisterParcel(
	ctx contractapi.TransactionContextInterface,
	parcelId, ownerDID, location string,
	propertyValue float64,
	ipfsCid string,
	riskScore float64,
	fabricTxId string,
) (string, error) {
	exists, err := s.parcelExists(ctx, parcelId)
	if err != nil {
		return "", err
	}
	if exists {
		return "", fmt.Errorf("parcel %s already exists", parcelId)
	}
	now := time.Now().UTC().Format(time.RFC3339)
	parcel := Parcel{
		DocType: "parcel", ParcelID: parcelId, OwnerDID: ownerDID, Location: location,
		PropertyValue: propertyValue, Status: "available", IPFSCid: ipfsCid, RiskScore: riskScore,
		EthAnchorTx: "", MerkleRoot: "", CreatedAt: now, UpdatedAt: now,
		OwnershipHistory: []string{ownerDID},
	}
	buf, err := json.Marshal(parcel)
	if err != nil {
		return "", err
	}
	if err := ctx.GetStub().PutState(parcelId, buf); err != nil {
		return "", err
	}
	return ctx.GetStub().GetTxID(), nil
}

func (s *SmartContract) TransferTitle(
	ctx contractapi.TransactionContextInterface,
	parcelId, newOwnerDID string,
	riskScore float64,
	ipfsCid, ethAnchorTx string,
) (string, error) {
	parcel, err := s.getParcel(ctx, parcelId)
	if err != nil {
		return "", err
	}
	if parcel.Status != "available" {
		return "", fmt.Errorf("parcel %s is not available for transfer (status: %s)", parcelId, parcel.Status)
	}
	parcel.OwnershipHistory = append(parcel.OwnershipHistory, newOwnerDID)
	parcel.OwnerDID = newOwnerDID
	parcel.Status = "transferred"
	parcel.RiskScore = riskScore
	if ipfsCid != "" {
		parcel.IPFSCid = ipfsCid
	}
	if ethAnchorTx != "" {
		parcel.EthAnchorTx = ethAnchorTx
	}
	parcel.UpdatedAt = time.Now().UTC().Format(time.RFC3339)
	buf, err := json.Marshal(parcel)
	if err != nil {
		return "", err
	}
	if err := ctx.GetStub().PutState(parcelId, buf); err != nil {
		return "", err
	}
	return ctx.GetStub().GetTxID(), nil
}

func (s *SmartContract) AnchorEthereumHash(
	ctx contractapi.TransactionContextInterface,
	parcelId, ethTxHash, merkleRoot string,
) error {
	parcel, err := s.getParcel(ctx, parcelId)
	if err != nil {
		return err
	}
	parcel.EthAnchorTx = ethTxHash
	parcel.MerkleRoot = merkleRoot
	parcel.UpdatedAt = time.Now().UTC().Format(time.RFC3339)
	buf, err := json.Marshal(parcel)
	if err != nil {
		return err
	}
	return ctx.GetStub().PutState(parcelId, buf)
}

func (s *SmartContract) GetParcel(ctx contractapi.TransactionContextInterface, parcelId string) (*Parcel, error) {
	return s.getParcel(ctx, parcelId)
}

func (s *SmartContract) GetAllParcels(ctx contractapi.TransactionContextInterface) ([]*Parcel, error) {
	iter, err := ctx.GetStub().GetStateByRange("", "")
	if err != nil {
		return nil, err
	}
	defer iter.Close()
	var parcels []*Parcel
	for iter.HasNext() {
		kv, err := iter.Next()
		if err != nil {
			return nil, err
		}
		var p Parcel
		if err := json.Unmarshal(kv.Value, &p); err != nil {
			continue // skip malformed entries
		}
		if p.DocType == "parcel" {
			parcels = append(parcels, &p)
		}
	}
	return parcels, nil
}

func (s *SmartContract) GetParcelHistory(
	ctx contractapi.TransactionContextInterface,
	parcelId string,
) ([]HistoricalEntry, error) {
	iter, err := ctx.GetStub().GetHistoryForKey(parcelId)
	if err != nil {
		return nil, err
	}
	defer iter.Close()
	var entries []HistoricalEntry
	for iter.HasNext() {
		mod, err := iter.Next()
		if err != nil {
			return nil, err
		}
		entry := HistoricalEntry{
			TxId:      mod.TxId,
			Timestamp: time.Unix(mod.Timestamp.Seconds, int64(mod.Timestamp.Nanos)).UTC().Format(time.RFC3339),
			IsDelete:  mod.IsDelete,
		}
		if !mod.IsDelete {
			var p Parcel
			if err := json.Unmarshal(mod.Value, &p); err == nil {
				entry.Value = &p
			}
		}
		entries = append(entries, entry)
	}
	return entries, nil
}

func (s *SmartContract) QueryParcelsByOwner(
	ctx contractapi.TransactionContextInterface,
	ownerDID string,
) ([]*Parcel, error) {
	query := fmt.Sprintf(`{"selector":{"docType":"parcel","ownerDID":"%s"}}`, ownerDID)
	iter, err := ctx.GetStub().GetQueryResult(query)
	if err != nil {
		return nil, err
	}
	defer iter.Close()
	var out []*Parcel
	for iter.HasNext() {
		kv, err := iter.Next()
		if err != nil {
			return nil, err
		}
		var p Parcel
		if err := json.Unmarshal(kv.Value, &p); err != nil {
			continue
		}
		out = append(out, &p)
	}
	return out, nil
}

func (s *SmartContract) parcelExists(ctx contractapi.TransactionContextInterface, parcelId string) (bool, error) {
	buf, err := ctx.GetStub().GetState(parcelId)
	if err != nil {
		return false, err
	}
	return buf != nil, nil
}

func (s *SmartContract) getParcel(ctx contractapi.TransactionContextInterface, parcelId string) (*Parcel, error) {
	buf, err := ctx.GetStub().GetState(parcelId)
	if err != nil {
		return nil, err
	}
	if buf == nil {
		return nil, fmt.Errorf("parcel %s not found", parcelId)
	}
	var p Parcel
	if err := json.Unmarshal(buf, &p); err != nil {
		return nil, err
	}
	return &p, nil
}

func main() {
	cc, err := contractapi.NewChaincode(&SmartContract{})
	if err != nil {
		fmt.Printf("Error creating chaincode: %v\n", err)
		return
	}
	if err := cc.Start(); err != nil {
		fmt.Printf("Error starting chaincode: %v\n", err)
	}
}
