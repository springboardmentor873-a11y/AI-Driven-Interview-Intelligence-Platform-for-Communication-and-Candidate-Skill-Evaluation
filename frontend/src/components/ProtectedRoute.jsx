import { Navigate } from "react-router-dom";
import { roleDashboardPath, useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ allowedRoles, children }) {
  const { accessToken, profile, authChecking } = useAuth();

  if (!accessToken) {
    return <Navigate to="/login" replace />;
  }

  if (authChecking || !profile) {
    return (
      <main className="auth-shell">
        <section className="auth-card">
          <p className="eyebrow">SMARTHIRE AI</p>
          <h1>Loading workspace...</h1>
        </section>
      </main>
    );
  }

  if (allowedRoles && !allowedRoles.includes(profile.role)) {
    return <Navigate to={roleDashboardPath(profile.role)} replace />;
  }

  return children;
}
