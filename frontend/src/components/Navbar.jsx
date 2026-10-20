import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import BrandMark from "./BrandMark";
import { useEffect, useState } from "react";
import { useLang } from "../i18n/LanguageContext";
import { useTheme } from "../theme/ThemeContext";

function SunIcon(){return <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="1.8"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.42 1.42M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.42-1.42M17.66 6.34l1.41-1.41"/></svg>}
function MoonIcon(){return <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M20.5 14.7A8.5 8.5 0 0 1 9.3 3.5 8.6 8.6 0 1 0 20.5 14.7Z"/></svg>}

export default function Navbar(){
  const {user,isAdmin,logout}=useAuth();
  const navigate=useNavigate();
  const location=useLocation();
  const {t,lang,setLang}=useLang();
  const {theme,toggleTheme}=useTheme();
  const [scrolled,setScrolled]=useState(false);
  useEffect(()=>{const f=()=>setScrolled(window.scrollY>8);f();window.addEventListener("scroll",f,{passive:true});return()=>window.removeEventListener("scroll",f)},[]);
  const navClass=(path)=>`hidden md:inline-flex px-3 py-2 rounded-xl font-semibold ${location.pathname===path?"bg-basira-cream/10 text-basira-cream":"text-basira-cream-dim hover:text-basira-cream hover:bg-basira-cream/5"}`;
  return <nav className={`sticky top-0 z-50 border-b transition-all duration-300 ${scrolled?"border-basira-cream/10 basira-glass":"border-transparent bg-transparent"}`}>
    <div className="max-w-7xl mx-auto px-4 sm:px-6 h-[72px] flex items-center justify-between gap-4">
      <Link to="/" className="flex items-center gap-3 group" aria-label={t("brand")}><BrandMark layout="inline" size={48}/><span className="hidden sm:block text-[10px] uppercase tracking-[.18em] text-basira-cream-dim" dir="ltr">The Truth Behind<br/>the Stock Market</span></Link>
      <div className="flex items-center gap-1.5 sm:gap-2 text-sm">
        {user&&<><Link to="/dashboard" className={navClass("/dashboard")}>{t("navDashboard")}</Link><Link to="/watchlist" className={navClass("/watchlist")}>{t("navWatchlist")}</Link>{isAdmin&&<Link to="/admin" className={navClass("/admin")}>{t("navAdmin")}</Link>}</>}
        <button onClick={toggleTheme} className="w-10 h-10 rounded-xl border border-basira-cream/15 hover:border-basira-cream/30 hover:bg-basira-cream/10 grid place-items-center" aria-label={theme==="dark"?t("themeLight"):t("themeDark")} title={theme==="dark"?t("themeLight"):t("themeDark")}>{theme==="dark"?<SunIcon/>:<MoonIcon/>}</button>
        <button onClick={()=>setLang(lang==="ar"?"en":"ar")} className="h-10 px-3 rounded-xl border border-basira-cream/15 hover:border-basira-cream/30 hover:bg-basira-cream/10 font-bold">{t("switchLang")}</button>
        {user?<><div className="hidden lg:flex items-center gap-2 px-3 py-2 rounded-xl bg-basira-cream/5"><span className="w-7 h-7 rounded-full bg-basira-cream text-basira-navy grid place-items-center font-black">{(user.full_name||"B").trim().charAt(0)}</span><span className="max-w-[130px] truncate font-semibold">{user.full_name}</span></div><button onClick={()=>{logout();navigate("/")}} className="h-10 px-3 sm:px-4 rounded-xl border border-basira-cream/15 hover:bg-basira-cream/10 font-semibold">{t("navLogout")}</button></>:<><Link to="/login" className="hidden sm:inline-flex h-10 items-center px-4 rounded-xl hover:bg-basira-cream/10 font-semibold">{t("navLogin")}</Link><Link to="/register" className="h-10 inline-flex items-center px-4 rounded-xl bg-basira-cream text-basira-navy font-black shadow-basira-soft hover:-translate-y-0.5">{t("navStart")}</Link></>}
      </div>
    </div>
  </nav>;
}
