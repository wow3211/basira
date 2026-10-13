import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import Logo from "./Logo";
import { useLang } from "../i18n/LanguageContext";

export default function Navbar() {
  const { user, isAdmin, logout } = useAuth();
  const navigate = useNavigate();
  const { t, lang, setLang } = useLang();

  return (
    <nav className="sticky top-0 z-50 backdrop-blur-md bg-basira-navy/80 border-b border-basira-cream/10">
      <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-3">
          <Logo size="sm" animated={false} />
          <span className="font-black text-xl tracking-tight">{t("brand")}</span>
        </Link>

        <div className="flex items-center gap-6 text-sm">
          <button
            onClick={() => setLang(lang === "ar" ? "en" : "ar")}
            className="px-3 py-1.5 rounded-lg border border-basira-cream/30 hover:bg-basira-cream/10 transition-colors font-semibold"
            aria-label="Switch language"
          >
            {t("switchLang")}
          </button>
          {user ? (
            <>
              <Link to="/dashboard" className="hover:text-white transition-colors">
                {t("navDashboard")}
              </Link>
              <Link to="/watchlist" className="hover:text-white transition-colors">
                {t("navWatchlist")}
              </Link>
              {isAdmin && (
                <Link to="/admin" className="hover:text-white transition-colors">
                  {t("navAdmin")}
                </Link>
              )}
              <span className="text-basira-cream-dim">{user.full_name}</span>
              <button
                onClick={() => {
                  logout();
                  navigate("/");
                }}
                className="px-4 py-2 rounded-lg bg-basira-cream/10 hover:bg-basira-cream/20 transition-colors"
              >
                {t("navLogout")}
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="hover:text-white transition-colors">
                {t("navLogin")}
              </Link>
              <Link
                to="/register"
                className="px-4 py-2 rounded-lg bg-basira-cream text-basira-navy font-bold hover:opacity-90 transition-opacity"
              >
                {t("navStart")}
              </Link>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}
