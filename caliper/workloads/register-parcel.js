"use strict";
const { WorkloadModuleBase } = require("@hyperledger/caliper-core");

class RegisterParcelWorkload extends WorkloadModuleBase {
  constructor() { super(); this.txIndex = 0; }

  async initializeWorkloadModule(workerIdx, totalWorkers, roundIdx, args, sutAdapter, sutContext) {
    await super.initializeWorkloadModule(workerIdx, totalWorkers, roundIdx, args, sutAdapter, sutContext);
    this.workerIdx = workerIdx;
  }

  async submitTransaction() {
    this.txIndex++;
    const id = `BENCH-W${this.workerIdx}-${Date.now()}-${this.txIndex}`;
    const args = {
      contractId:       "land-registry",
      contractFunction: "RegisterParcel",
      contractArguments: [
        id,
        `did:landreg:bench-${this.workerIdx}`,
        "Bench Location",
        (5_000_000 + Math.random() * 5_000_000).toFixed(2),
        "QmBenchCid",
        Math.random().toFixed(3),
        ""
      ],
      readOnly: false,
    };
    await this.sutAdapter.sendRequests(args);
  }
}

module.exports.createWorkloadModule = () => new RegisterParcelWorkload();
