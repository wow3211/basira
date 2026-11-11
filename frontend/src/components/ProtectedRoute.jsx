import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useLang } from "../i18n/LanguageContext";

/** Wrap any route that requires login. `adminOnly` also gates UC07-10 pages. */
export default function ProtectedRoute({ children, adminOnly = false }) {
  const { user, isAdmin, loading } = useAuth();
  const { t } = useLang();

  if (loading) {
    return <div className="text-center py-24 text-basira-cream-dim">{t("authChecking")}</div>;
  }
  if (!user) return <Navigate to="/login" replace />;
  if (adminOnly && !isAdmin) return <Navigate to="/dashboard" replace />;

  return children;
}
