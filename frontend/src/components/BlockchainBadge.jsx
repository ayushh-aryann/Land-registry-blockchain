import React, { useState } from "react";
import toast from "react-hot-toast";

export default function BlockchainBadge({ label, value, link }) {
  const [copied, setCopied] = useState(false);
  if (!value) return null;
  return (
    <div className="card">
      <div className="flex items-center justify-between">
        <div>
          <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
          <div className="mono text-sm break-all">{value}</div>
        </div>
        <div className="flex gap-2 shrink-0">
          <button
            className="btn btn-ghost text-xs"
            onClick={() => {
              navigator.clipboard.writeText(value);
              setCopied(true);
              toast.success("Copied");
              setTimeout(() => setCopied(false), 1500);
            }}
          >
            {copied ? "Copied" : "Copy"}
          </button>
          {link && (
            <a className="btn btn-ghost text-xs" href={link} target="_blank" rel="noreferrer">
              Open
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
