import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import Logo from "./Logo";

export default function Navbar() {
  const { user, isAdmin, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <nav className="sticky top-0 z-50 backdrop-blur-md bg-basira-navy/80 border-b border-basira-cream/10">
      <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-3">
          <Logo size="sm" animated={false} />
          <span className="font-black text-xl tracking-tight">بصيرة</span>
        </Link>

        <div className="flex items-center gap-6 text-sm">
          {user ? (
            <>
              <Link to="/dashboard" className="hover:text-white transition-colors">
                لوحتي
              </Link>
              <Link to="/watchlist" className="hover:text-white transition-colors">
                قائمة المتابعة
              </Link>
              {isAdmin && (
                <Link to="/admin" className="hover:text-white transition-colors">
                  لوحة الإدارة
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
                تسجيل خروج
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="hover:text-white transition-colors">
                تسجيل دخول
              </Link>
              <Link
                to="/register"
                className="px-4 py-2 rounded-lg bg-basira-cream text-basira-navy font-bold hover:opacity-90 transition-opacity"
              >
                ابدأ الآن
              </Link>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}
