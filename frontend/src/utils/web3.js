import { ethers } from "ethers";
import addresses from "../contracts/addresses.json";
import anchorAbi from "../contracts/abi/LandRegistryAnchor.json";

export async function getProvider() {
  const url = import.meta.env.VITE_ETH_URL || "http://localhost:8545";
  return new ethers.JsonRpcProvider(url);
}

export async function getAnchorContract() {
  const provider = await getProvider();
  return new ethers.Contract(addresses.LandRegistryAnchor, anchorAbi, provider);
}

export async function verifyOnEthereum(parcelId) {
  try {
    const c = await getAnchorContract();
    const id = ethers.encodeBytes32String(parcelId.slice(0, 31));
    return await c.verify(id);
  } catch {
    return false;
  }
}
