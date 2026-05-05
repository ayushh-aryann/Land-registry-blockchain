"use strict";
const { WorkloadModuleBase } = require("@hyperledger/caliper-core");

class QueryParcelWorkload extends WorkloadModuleBase {
  async initializeWorkloadModule(workerIdx, totalWorkers, roundIdx, args, sutAdapter, sutContext) {
    await super.initializeWorkloadModule(workerIdx, totalWorkers, roundIdx, args, sutAdapter, sutContext);
    this.workerIdx = workerIdx;
    this.knownIds = ["PARCEL001", "PARCEL002", "PARCEL003"];
  }

  async submitTransaction() {
    const id = this.knownIds[Math.floor(Math.random() * this.knownIds.length)];
    await this.sutAdapter.sendRequests({
      contractId:       "land-registry",
      contractFunction: "GetParcel",
      contractArguments: [id],
      readOnly: true,
    });
  }
}

module.exports.createWorkloadModule = () => new QueryParcelWorkload();
