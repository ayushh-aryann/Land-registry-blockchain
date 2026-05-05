const fs   = require("fs");
const path = require("path");
const hre  = require("hardhat");

async function main() {
  const [deployer] = await hre.ethers.getSigners();
  console.log("Deploying with:", deployer.address);
  console.log("Balance:", (await hre.ethers.provider.getBalance(deployer.address)).toString());

  const Anchor = await hre.ethers.getContractFactory("LandRegistryAnchor");
  const anchor = await Anchor.deploy();
  await anchor.waitForDeployment();
  const anchorAddr = await anchor.getAddress();
  console.log("LandRegistryAnchor deployed to:", anchorAddr);

  const Registry = await hre.ethers.getContractFactory("LandRegistry");
  const registry = await Registry.deploy();
  await registry.waitForDeployment();
  const registryAddr = await registry.getAddress();
  console.log("LandRegistry deployed to:", registryAddr);

  const out = {
    network: hre.network.name,
    chainId: hre.network.config.chainId,
    LandRegistryAnchor: anchorAddr,
    LandRegistry: registryAddr,
    deployer: deployer.address,
    deployedAt: new Date().toISOString()
  };

  // Write to frontend addresses.json AND backend
  const addressesDir = path.resolve(__dirname, "../../frontend/src/contracts");
  fs.mkdirSync(addressesDir, { recursive: true });
  fs.writeFileSync(path.join(addressesDir, "addresses.json"), JSON.stringify(out, null, 2));

  const backendDir = path.resolve(__dirname, "../../backend/blockchain");
  fs.mkdirSync(backendDir, { recursive: true });
  fs.writeFileSync(path.join(backendDir, "contract_addresses.json"), JSON.stringify(out, null, 2));

  // Copy ABIs
  const abiOut = path.resolve(__dirname, "../../backend/blockchain/abi");
  fs.mkdirSync(abiOut, { recursive: true });
  for (const name of ["LandRegistryAnchor", "LandRegistry"]) {
    const artifact = require(`../artifacts/${name}.sol/${name}.json`);
    fs.writeFileSync(path.join(abiOut, `${name}.json`), JSON.stringify(artifact.abi, null, 2));
  }

  const feAbi = path.resolve(__dirname, "../../frontend/src/contracts/abi");
  fs.mkdirSync(feAbi, { recursive: true });
  for (const name of ["LandRegistryAnchor", "LandRegistry"]) {
    const artifact = require(`../artifacts/${name}.sol/${name}.json`);
    fs.writeFileSync(path.join(feAbi, `${name}.json`), JSON.stringify(artifact.abi, null, 2));
  }

  console.log("Addresses + ABIs written to frontend and backend.");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
