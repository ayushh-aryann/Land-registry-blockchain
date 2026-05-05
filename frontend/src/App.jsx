import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import Login from "./pages/Login.jsx";
import Register from "./pages/Register.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import SubmitLand from "./pages/SubmitLand.jsx";
import Records from "./pages/Records.jsx";
import RecordDetail from "./pages/RecordDetail.jsx";
import Verify from "./pages/Verify.jsx";
import AuditTrail from "./pages/AuditTrail.jsx";
import FabricExplorer from "./pages/FabricExplorer.jsx";
import Layout from "./components/Layout.jsx";
import { getUser } from "./utils/api.js";

function Protected({ children, roles }) {
  const u = getUser();
  if (!u) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(u.role)) return <Navigate to="/dashboard" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login"  element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/verify" element={<Verify />} />
      <Route path="/" element={<Protected><Layout /></Protected>}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard"           element={<Dashboard />} />
        <Route path="submit"              element={<SubmitLand />} />
        <Route path="records"             element={<Records />} />
        <Route path="records/:id"         element={<RecordDetail />} />
        <Route path="fabric"              element={<FabricExplorer />} />
        <Route path="audit"
               element={<Protected roles={["auditor","admin"]}><AuditTrail /></Protected>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
