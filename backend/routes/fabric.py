"""Fabric-specific routes (network status, history, queries)."""
from fastapi import APIRouter, Depends, HTTPException

from backend.blockchain import fabric_client
from backend.utils.auth import get_current_user

router = APIRouter(prefix="/api/fabric", tags=["fabric"])


@router.get("/network")
def network(user=Depends(get_current_user)):
    return fabric_client.get_client().network_status()


@router.get("/parcels")
def parcels(user=Depends(get_current_user)):
    return fabric_client.get_client().get_all_parcels()


@router.get("/parcel/{parcel_id}")
def parcel(parcel_id: str, user=Depends(get_current_user)):
    p = fabric_client.get_client().query_chaincode("GetParcel", [parcel_id])
    if not p:
        raise HTTPException(status_code=404, detail="parcel not found in Fabric ledger")
    return p


@router.get("/parcel/{parcel_id}/history")
def history(parcel_id: str, user=Depends(get_current_user)):
    return fabric_client.get_client().get_transaction_history(parcel_id)


@router.get("/parcels/owner/{owner_did}")
def by_owner(owner_did: str, user=Depends(get_current_user)):
    return fabric_client.get_client().query_chaincode("QueryParcelsByOwner", [owner_did]) or []
