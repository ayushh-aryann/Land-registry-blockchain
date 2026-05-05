import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import api, { setAuth } from "../utils/api.js";

export default function Register() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("citizen");
  const [did, setDid] = useState(null);
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    try {
      const { data } = await api.post("/api/auth/register", { username, password, role });
      setAuth(data.token, data.user);
      setDid(data.user.did);
      toast.success("Account created");
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Registration failed");
    } finally { setBusy(false); }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-brand-900 via-brand-700 to-brand-500 p-4">
      <div className="w-full max-w-md card">
        <h1 className="text-2xl font-bold text-slate-800">Create account</h1>
        <p className="text-sm text-slate-500 mb-4">A self-sovereign DID will be generated for you.</p>
        {did ? (
          <div className="space-y-4">
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200">
              <div className="text-xs text-emerald-700">Your DID</div>
              <div className="mono text-sm break-all text-emerald-900">{did}</div>
            </div>
            <button className="btn btn-primary w-full" onClick={() => nav("/dashboard")}>
              Continue to dashboard
            </button>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            <div>
              <label className="label">Username</label>
              <input className="input" value={username} onChange={e => setUsername(e.target.value)} required />
            </div>
            <div>
              <label className="label">Password</label>
              <input type="password" className="input" value={password} onChange={e => setPassword(e.target.value)} required />
            </div>
            <div>
              <label className="label">Role</label>
              <select className="input" value={role} onChange={e => setRole(e.target.value)}>
                <option value="citizen">Citizen</option>
                <option value="registrar">Registrar</option>
                <option value="auditor">Auditor</option>
                <option value="admin">Admin</option>
              </select>
            </div>
            <button disabled={busy} className="btn btn-primary w-full">
              {busy ? "Creating…" : "Register"}
            </button>
            <div className="text-center text-sm text-slate-500">
              Have an account? <Link className="text-brand-600 hover:underline" to="/login">Sign in</Link>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
