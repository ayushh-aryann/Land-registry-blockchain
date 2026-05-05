import React from "react";
import { useNavigate } from "react-router-dom";
import { getUser, logout } from "../utils/api.js";

export default function Navbar() {
  const u = getUser();
  const nav = useNavigate();
  return (
    <header className="h-14 px-6 border-b border-slate-200 bg-white flex items-center justify-between">
      <div className="text-sm text-slate-500">Validate-then-Commit · Fabric · Ethereum · IPFS</div>
      <div className="flex items-center gap-3">
        <span className="text-sm text-slate-600">
          {u?.username} <span className="badge bg-slate-100 text-slate-700 ml-1">{u?.role}</span>
        </span>
        <button className="btn btn-ghost text-sm" onClick={() => { logout(); nav("/login"); }}>
          Sign out
        </button>
      </div>
    </header>
  );
}
