import { useEffect, useId, useRef, useState } from "react";
import { GLOSSARY } from "../data/glossary";
import { useLang } from "../i18n/LanguageContext";

// A financial term with a plain-language explanation. The label gets a small
// "?" button; pressing it (or focusing it with the keyboard) opens the
// explanation, and Escape or a click elsewhere closes it.
export default function Term({ id, children, className = "" }) {
  const { lang, t } = useLang();
  const entry = GLOSSARY[id]?.[lang === "en" ? "en" : "ar"];
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const tipId = useId();

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => e.key === "Escape" && setOpen(false);
    const onClick = (e) => box.current && !box.current.contains(e.target) && setOpen(false);
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onClick);
    };
  }, [open]);

  if (!entry) return children;
  return (
    <span ref={box} className={`relative inline-flex items-center gap-1 ${className}`}>
      <span>{children}</span>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-controls={tipId}
        aria-label={t("glossaryExplain", { term: entry.term })}
        className="w-4 h-4 shrink-0 rounded-full border border-basira-cream/30 text-[10px] leading-none font-bold text-basira-cream-dim hover:text-basira-gold hover:border-basira-gold focus-visible:outline focus-visible:outline-2 focus-visible:outline-basira-gold"
      >
        ?
      </button>
      {open && (
        <span
          id={tipId}
          role="tooltip"
          className="absolute z-30 top-full mt-2 start-0 w-64 max-w-[80vw] rounded-xl border border-basira-cream/20 bg-basira-ink p-3 text-start shadow-basira"
        >
          <span className="block text-sm font-black text-basira-gold mb-1">{entry.term}</span>
          <span className="block text-xs leading-6 font-normal text-basira-cream normal-case tracking-normal">{entry.text}</span>
        </span>
      )}
    </span>
  );
}
