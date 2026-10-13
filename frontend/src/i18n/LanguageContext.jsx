import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { translations } from "./translations";

const LanguageContext = createContext(null);

function readSavedLang() {
  try {
    const saved = localStorage.getItem("basira_lang");
    if (saved === "ar" || saved === "en") return saved;
  } catch {
    /* storage unavailable - fall back to Arabic */
  }
  return "ar";
}

export function LanguageProvider({ children }) {
  const [lang, setLangState] = useState(readSavedLang);

  // Keep <html lang/dir> in sync so the whole page (and the browser's own
  // form controls, scrollbars, etc.) flips direction with the language.
  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    document.title = lang === "ar" ? "بصيرة | Basira" : "Basira | بصيرة";
  }, [lang]);

  const setLang = useCallback((next) => {
    setLangState(next);
    try {
      localStorage.setItem("basira_lang", next);
    } catch {
      /* ignore */
    }
  }, []);

  const t = useCallback(
    (key, vars) => {
      let text = translations[lang]?.[key] ?? translations.ar[key] ?? key;
      if (vars) {
        for (const [name, value] of Object.entries(vars)) {
          text = text.replaceAll(`{${name}}`, String(value));
        }
      }
      return text;
    },
    [lang]
  );

  const value = useMemo(() => ({ lang, setLang, t, isRtl: lang === "ar" }), [lang, setLang, t]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useLang() {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error("useLang must be used inside <LanguageProvider>");
  return ctx;
}
