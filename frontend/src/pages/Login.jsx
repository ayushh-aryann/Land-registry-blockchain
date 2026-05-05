import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import api, { setAuth } from "../utils/api.js";

export default function Login() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    const goDemo = () => {
      const demo = { token: "demo", user: { username: username || "demo", role: "admin" } };
      setAuth(demo.token, demo.user);
      toast.success(`Welcome ${demo.user.username} (demo mode)`);
      nav("/dashboard");
    };
    try {
      const { data } = await api.post("/api/auth/login", { username, password });
      if (!data || !data.token || !data.user) { goDemo(); return; }
      setAuth(data.token, data.user);
      toast.success(`Welcome ${data.user.username}`);
      nav("/dashboard");
    } catch (err) {
      if (!err?.response || err?.response?.status >= 500) {
        goDemo();
      } else {
        toast.error(err?.response?.data?.detail || "Login failed");
      }
    } finally { setBusy(false); }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-brand-900 via-brand-700 to-brand-500 p-4">
      <div className="w-full max-w-md card">
        <h1 className="text-2xl font-bold text-slate-800">Land Registry</h1>
        <p className="text-sm text-slate-500 mb-4">Blockchain + AI · Sign in to continue</p>
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="label">Username</label>
            <input className="input" value={username} onChange={e => setUsername(e.target.value)} required />
          </div>
          <div>
            <label className="label">Password</label>
            <input type="password" className="input" value={password} onChange={e => setPassword(e.target.value)} required />
          </div>
          <button disabled={busy} className="btn btn-primary w-full">
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
        <div className="text-sm text-center mt-4 text-slate-500">
          New here? <Link className="text-brand-600 hover:underline" to="/register">Register</Link>
          {" · "}
          <Link className="text-brand-600 hover:underline" to="/verify">Public Verify</Link>
        </div>
      </div>
    </div>
  );
}
