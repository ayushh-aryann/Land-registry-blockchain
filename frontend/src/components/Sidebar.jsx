import React from "react";
import { NavLink } from "react-router-dom";
import { getUser } from "../utils/api.js";

const items = [
  { to: "/dashboard", label: "Dashboard",        icon: "" },
  { to: "/submit",    label: "Submit Land",      icon: "" },
  { to: "/records",   label: "Records",          icon: "" },
  { to: "/fabric",    label: "Fabric Explorer",  icon: "" },
  { to: "/audit",     label: "Audit Trail",      icon: "", roles: ["auditor","admin"] },
  { to: "/verify",    label: "Public Verify",    icon: "" },
];

export default function Sidebar() {
  const u = getUser();
  return (
    <aside className="w-64 bg-slate-900 text-slate-100 flex flex-col">
      <div className="px-6 py-5 border-b border-slate-800">
        <div className="text-lg font-bold tracking-wide">LandReg</div>
        <div className="text-xs text-slate-400">Blockchain + AI</div>
      </div>
      <nav className="flex-1 py-3">
        {items
          .filter(i => !i.roles || (u && i.roles.includes(u.role)))
          .map(i => (
            <NavLink
              key={i.to}
              to={i.to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-6 py-2.5 text-sm transition ${
                  isActive ? "bg-brand-600/20 text-white border-l-4 border-brand-500"
                           : "text-slate-300 hover:bg-slate-800"
                }`
              }
            >
              <span>{i.label}</span>
            </NavLink>
          ))}
      </nav>
      <div className="px-6 py-3 text-xs text-slate-500 border-t border-slate-800">
        v1.0.0 · prototype
      </div>
    </aside>
  );
}
