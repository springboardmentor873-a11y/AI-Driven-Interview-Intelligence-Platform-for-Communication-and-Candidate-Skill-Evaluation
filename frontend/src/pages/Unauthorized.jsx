import { Link } from "react-router-dom";
import { Home, ShieldAlert } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import BrandLogo from "../components/BrandLogo";

export default function Unauthorized() {
  const { user, defaultDashboardPath } = useAuth();

  return (
    <div className="min-h-screen auth-atmosphere flex flex-col items-center justify-center p-6 text-ink-primary">
      <div className="mb-6">
        <BrandLogo size="md" />
      </div>
      <div className="bg-white border border-line rounded-3xl max-w-md w-full text-center p-8 sm:p-9 shadow-hero">
        <div className="h-14 w-14 rounded-2xl bg-blush border border-blush-border text-blush-deep flex items-center justify-center mx-auto mb-5">
          <ShieldAlert size={26} />
        </div>
        <h1 className="text-xl font-bold text-ocean-deep tracking-tight mb-2">
          Access Restricted
        </h1>
        <p className="text-sm text-ink-secondary leading-relaxed mb-6">
          You do not have the required role permissions to view this section of
          the platform. Your account is currently authorized as{" "}
          <strong className="text-ink-primary capitalize">
            {user?.roles?.join(", ") || "guest"}
          </strong>
          .
        </p>
        <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
          <Link to={defaultDashboardPath} className="btn-primary w-full sm:w-auto">
            <Home size={15} />
            <span>Return to Workspace</span>
          </Link>
          <Link to="/workspace" className="btn-secondary w-full sm:w-auto">
            <span>Switch Workspace</span>
          </Link>
        </div>
      </div>
    </div>
  );
}
