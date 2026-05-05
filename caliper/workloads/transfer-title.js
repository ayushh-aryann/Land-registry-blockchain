"use strict";
const { WorkloadModuleBase } = require("@hyperledger/caliper-core");

class TransferTitleWorkload extends WorkloadModuleBase {
  constructor() { super(); this.txIndex = 0; }

  async initializeWorkloadModule(workerIdx, totalWorkers, roundIdx, args, sutAdapter, sutContext) {
    await super.initializeWorkloadModule(workerIdx, totalWorkers, roundIdx, args, sutAdapter, sutContext);
    this.workerIdx = workerIdx;
    // Pre-create parcels we will transfer
    for (let i = 0; i < 5; i++) {
      const id = `BENCHT-W${this.workerIdx}-${i}`;
      try {
        await this.sutAdapter.sendRequests({
          contractId: "land-registry",
          contractFunction: "RegisterParcel",
          contractArguments: [
            id, `did:landreg:bt-${this.workerIdx}-${i}`,
            "Bench Loc", "1000000.00", "QmTBench", "0.05", ""
          ],
          readOnly: false,
        });
      } catch (e) { /* ignore */ }
    }
    this.parcelIds = Array.from({ length: 5 }, (_, i) => `BENCHT-W${this.workerIdx}-${i}`);
  }

  async submitTransaction() {
    this.txIndex++;
    const id = this.parcelIds[this.txIndex % this.parcelIds.length];
    const newOwner = `did:landreg:new-${this.workerIdx}-${this.txIndex}`;
    await this.sutAdapter.sendRequests({
      contractId:       "land-registry",
      contractFunction: "TransferTitle",
      contractArguments: [id, newOwner, "0.10", "QmNewCid", "0xeth"],
      readOnly: false,
    });
  }
}

module.exports.createWorkloadModule = () => new TransferTitleWorkload();
