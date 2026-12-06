import { NavLink, useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { useAuth } from "../context/AuthContext";
import { useLang } from "../i18n/LanguageContext";
import { useTheme } from "../theme/ThemeContext";
import BrandMark from "./BrandMark";

const icon = (d) => (
  <svg viewBox="0 0 24 24" className="w-5 h-5 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
    {d}
  </svg>
);
const ICONS = {
  home: icon(<><path d="M3 10.5 12 3l9 7.5" /><path d="M5 9.5V20h5v-6h4v6h5V9.5" /></>),
  analysis: icon(<><path d="M4 19V9m5 10V5m5 14v-7m5 7V3" /></>),
  watchlist: icon(<path d="m12 3.5 2.6 5.3 5.9.9-4.2 4.1 1 5.8L12 16.9 6.7 19.6l1-5.8-4.2-4.1 5.9-.9L12 3.5Z" />),
  admin: icon(<><path d="M12 3 5 6v5c0 4.5 3 8.3 7 10 4-1.7 7-5.5 7-10V6l-7-3Z" /><path d="m9.5 12 1.8 1.8 3.4-3.6" /></>),
  radar: icon(<><circle cx="12" cy="12" r="8.5" /><circle cx="12" cy="12" r="4.5" /><path d="M12 12l5-5" /><circle cx="12" cy="12" r="0.8" fill="currentColor" /></>),
  advisor: icon(<><path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4A2 2 0 0 0 19 18l-5-9V3" /><path d="M7.5 15h9" /></>),
  trophy: icon(<><path d="M8 4h8v5a4 4 0 0 1-8 0V4Z" /><path d="M8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4" /><path d="M12 13v4M8.5 20h7M10 17h4" /></>),
  school: icon(<><path d="M3 9l9-5 9 5-9 5-9-5Z" /><path d="M7 11.5V16c1.5 1.3 3.2 2 5 2s3.5-.7 5-2v-4.5" /><path d="M21 9v5" /></>),
  logout: icon(<><path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3" /><path d="M10 8l-4 4 4 4M6 12h10" /></>),
  sun: icon(<><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>),
  moon: icon(<path d="M20.5 14.7A8.5 8.5 0 0 1 9.3 3.5 8.6 8.6 0 1 0 20.5 14.7Z" />),
  close: icon(<path d="M6 6l12 12M18 6 6 18" />),
};

function SidebarBody({ onNavigate }) {
  const { user, isAdmin, logout } = useAuth();
  const { t, lang, setLang } = useLang();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const items = [
    { to: "/home", label: t("navHome"), icon: ICONS.home },
    { to: "/dashboard", label: t("navDashboard"), icon: ICONS.analysis },
    { to: "/watchlist", label: t("navWatchlist"), icon: ICONS.watchlist },
    { to: "/leaders", label: t("navLeaders"), icon: ICONS.trophy },
    { to: "/crises", label: t("navCrises"), icon: ICONS.radar },
    { to: "/investors", label: t("navInvestors"), icon: ICONS.school },
    ...(isAdmin ? [{ to: "/advisor", label: t("navAdvisor"), icon: ICONS.advisor }, { to: "/admin", label: t("navAdmin"), icon: ICONS.admin }] : []),
  ];

  return (
    <div className="h-full flex flex-col">
      <div className="px-6 pt-7 pb-6 border-b border-basira-cream/10">
        <NavLink to="/home" onClick={onNavigate} className="inline-block" aria-label={t("brand")}>
          <BrandMark layout="inline" size={46} />
        </NavLink>
        <p className="mt-3 text-[10px] leading-4 uppercase tracking-[.2em] text-basira-cream-dim" dir="ltr">
          The Truth Behind<br />the Stock Market
        </p>
      </div>

      <nav className="flex-1 px-3 py-5 space-y-1" aria-label={t("navMenu")}>
        {items.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={onNavigate}
            className={({ isActive }) =>
              `relative flex items-center gap-3 px-4 py-3 rounded-xl font-bold transition-colors ${
                isActive
                  ? "bg-basira-gold/15 text-basira-gold"
                  : "text-basira-cream-dim hover:text-basira-cream hover:bg-basira-cream/5"
              }`
            }
          >
            {({ isActive }) => (
              <>
                {isActive && <motion.span layoutId="sidebar-active" className="absolute inset-y-2 start-0 w-1 rounded-full bg-basira-gold" />}
                {item.icon}
                <span>{item.label}</span>
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="px-4 pb-6 space-y-3">
        <div className="flex gap-2">
          <button
            onClick={() => setLang(lang === "ar" ? "en" : "ar")}
            className="flex-1 h-10 rounded-xl border border-basira-cream/15 hover:bg-basira-cream/10 font-bold text-sm"
          >
            {t("switchLang")}
          </button>
          <button
            onClick={toggleTheme}
            className="w-10 h-10 rounded-xl border border-basira-cream/15 hover:bg-basira-cream/10 grid place-items-center"
            aria-label={theme === "dark" ? t("themeLight") : t("themeDark")}
            title={theme === "dark" ? t("themeLight") : t("themeDark")}
          >
            {theme === "dark" ? ICONS.sun : ICONS.moon}
          </button>
        </div>
        <div className="flex items-center gap-3 rounded-xl bg-basira-cream/5 p-3">
          <span className="w-9 h-9 rounded-full bg-basira-cream text-basira-navy grid place-items-center font-black shrink-0">
            {(user?.full_name || "B").trim().charAt(0)}
          </span>
          <div className="min-w-0 flex-1">
            <p className="font-bold truncate">{user?.full_name}</p>
            <p className="text-xs text-basira-cream-dim truncate" dir="ltr">{user?.email}</p>
          </div>
          <button
            onClick={() => { logout(); navigate("/"); }}
            className="w-9 h-9 rounded-lg text-basira-cream-dim hover:text-basira-cream hover:bg-basira-cream/10 grid place-items-center"
            aria-label={t("navLogout")}
            title={t("navLogout")}
          >
            <span className="rtl:-scale-x-100 inline-flex">{ICONS.logout}</span>
          </button>
        </div>
      </div>
    </div>
  );
}

// Side navigation for signed-in users. It sits on the reading-start side:
// the right in Arabic, the left in English. On small screens it becomes a
// drawer opened from the top bar.
export default function Sidebar({ open, onClose, onOpen }) {
  const { t } = useLang();
  return (
    <>
      <aside className="hidden lg:block print:hidden fixed inset-y-0 start-0 w-72 z-40 border-e border-basira-cream/10 bg-basira-navy-light/60 backdrop-blur-xl">
        <SidebarBody />
      </aside>

      <header className="lg:hidden print:hidden sticky top-0 z-40 h-16 px-4 flex items-center justify-between border-b border-basira-cream/10 basira-glass">
        <BrandMark layout="inline" size={34} />
        <button
          onClick={onOpen}
          className="w-10 h-10 rounded-xl border border-basira-cream/15 grid place-items-center"
          aria-label={t("navMenu")}
        >
          <svg viewBox="0 0 24 24" className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
        </button>
      </header>

      <AnimatePresence>
        {open && (
          <>
            <motion.div
              className="lg:hidden fixed inset-0 z-50 bg-black/50"
              initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
              onClick={onClose}
            />
            <motion.aside
              className="lg:hidden fixed inset-y-0 start-0 w-72 max-w-[85vw] z-50 bg-basira-navy-light border-e border-basira-cream/10"
              initial={{ opacity: 0, x: document.documentElement.dir === "rtl" ? 40 : -40 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: document.documentElement.dir === "rtl" ? 40 : -40 }}
              transition={{ duration: 0.25 }}
            >
              <button onClick={onClose} className="absolute top-4 end-4 w-9 h-9 rounded-lg grid place-items-center hover:bg-basira-cream/10" aria-label={t("close")}>
                {ICONS.close}
              </button>
              <SidebarBody onNavigate={onClose} />
            </motion.aside>
          </>
        )}
      </AnimatePresence>
    </>
  );
}
