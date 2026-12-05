
import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

type UserRole = "job_seeker" | "recruiter" | "admin";

interface ProtectedRouteProps {
  allowedRoles?: UserRole[];
}

const ProtectedRoute = ({
  allowedRoles,
}: ProtectedRouteProps) => {
  const { user, isAuthenticated, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p>Loading SmartHire AI...</p>
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/" replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    const dashboard =
      user.role === "job_seeker"
        ? "/job-seeker"
        : user.role === "recruiter"
          ? "/recruiter"
          : "/";

    return <Navigate to={dashboard} replace />;
  }

  return <Outlet />;
};

export default ProtectedRoute;
