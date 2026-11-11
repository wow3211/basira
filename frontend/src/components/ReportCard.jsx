import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { getBrief } from "../api/assets";
import { useAuth } from "../context/AuthContext";
import { useLang } from "../i18n/LanguageContext";
import { Takeaway, ThreadSection } from "./Thread";

const RISK_STYLE = {
  Low: "bg-green-500/15 text-green-300 border-green-400/30",
  Medium: "bg-yellow-500/15 text-yellow-300 border-yellow-400/30",
  High: "bg-red-500/15 text-red-300 border-red-400/30",
};
const RISK_KEY = { Low: "riskLow", Medium: "riskMedium", High: "riskHigh" };

// Order and colour of the thread's sections.
const SECTIONS = [
  { key: "numbers", label: "thNumbers", accent: "bg-basira-cream" },
  { key: "strengths", label: "reportStrengths", accent: "bg-green-400" },
  { key: "risks", label: "reportRisks", accent: "bg-red-400" },
  { key: "plans", label: "aiPlans", accent: "bg-sky-400" },
  { key: "world", label: "thWorld", accent: "bg-sky-300" },
  { key: "why_price", label: "reportWhyPrice", accent: "bg-basira-gold" },
];

// One report, written like an analysis thread: a hook, "what is happening",
// the numbers, strengths, risks, plans, world events that touch the stock,
// why the price is where it is, and the bottom line. The calculated XAI
// evidence (ratios + strongest news) stays one click away underneath.
export default function ReportCard({ ticker, thesis, available }) {
  const { t, lang } = useLang();
  const { isAdmin } = useAuth();
  const [state, setState] = useState({ loading: false, data: null, error: "" });
  const inflight = useRef("");

  function load(force = false) {
    const key = `${ticker}|${lang}|${force}`;
    if (inflight.current === key) return; // one paid call even if React runs the effect twice
    inflight.current = key;
    setState((s) => ({ ...s, loading: true, error: "" }));
    getBrief(ticker, lang, force)
      .then((data) => setState({ loading: false, data, error: data.error || "" }))
      .catch((err) => setState((s) => ({ ...s, loading: false, error: err.response?.status === 429 ? t("errLimit") : t("aiError") })))
      .finally(() => { inflight.current = ""; });
  }

  useEffect(() => {
    setState({ loading: false, data: null, error: "" });
    if (available) load(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ticker, lang, available]);

  const brief = state.data?.brief;
  const hasBrief = brief && brief.version >= 4 && !state.loading;
  const sources = brief?.sources || {};
  const strengths = thesis?.strengths || [];
  const risks = thesis?.risks || [];
  const evidenceCount = strengths.length + risks.length;
  const evidenceDir = (s) => (s.startsWith('"') ? "ltr" : undefined);

  const evidenceList = (
    <div className="grid md:grid-cols-2 gap-4 text-xs leading-6 text-basira-cream-dim">
      <ul className="space-y-1.5">
        {strengths.map((s, i) => (
          <li key={i} className="flex gap-2"><span className="mt-2 w-1.5 h-1.5 rounded-full bg-green-400 shrink-0" /><span dir={evidenceDir(s)}>{s}</span></li>
        ))}
      </ul>
      <ul className="space-y-1.5">
        {risks.map((r, i) => (
          <li key={i} className="flex gap-2"><span className="mt-2 w-1.5 h-1.5 rounded-full bg-red-400 shrink-0" /><span dir={evidenceDir(r)}>{r}</span></li>
        ))}
      </ul>
    </div>
  );

  return (
    <article className="rounded-2xl border border-basira-gold/25 bg-basira-navy-light p-5 sm:p-7 space-y-5">
      <header className="flex items-center justify-between gap-3 flex-wrap">
        <h2 className="text-lg font-black">{t("reportTitle")}</h2>
        <div className="flex items-center gap-2">
          {thesis && (
            <span className={`text-xs px-3 py-1 rounded-full border font-bold ${RISK_STYLE[thesis.overall_assessment] || ""}`}>
              {t("overall")} {t(RISK_KEY[thesis.overall_assessment] || "riskMedium")}
            </span>
          )}
          {brief && !state.loading && (
            <button onClick={() => load(true)} title={t("aiRegenerate")} aria-label={t("aiRegenerate")}
              className="w-8 h-8 rounded-lg border border-basira-cream/20 text-basira-cream-dim hover:bg-basira-cream/10 grid place-items-center">
              <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v4h-4" /></svg>
            </button>
          )}
        </div>
      </header>

      {state.loading && (
        <div className="space-y-3" aria-live="polite">
          <p className="text-sm text-basira-gold">✦ {t("aiLoading")}</p>
          {[85, 95, 70].map((w) => <div key={w} className="h-3 rounded bg-basira-cream/10 animate-pulse" style={{ width: `${w}%` }} />)}
        </div>
      )}
      {state.error && !state.loading && <p className="text-sm text-red-300">{state.error}</p>}

      {hasBrief && (
        <div className="space-y-5">
          {brief.hook && <p className="text-xl sm:text-2xl font-black leading-snug text-basira-gold">{brief.hook}</p>}
          {brief.what_happening && (
            <section className="space-y-1">
              <h3 className="font-black text-[15px]">{t("thWhatHappening")}</h3>
              <p className="text-sm leading-7 text-basira-cream/90">{brief.what_happening}</p>
            </section>
          )}
          {SECTIONS.map((s) => (
            <ThreadSection key={s.key} title={t(s.label)} points={brief[s.key]} sources={sources} accent={s.accent} />
          ))}
          <Takeaway label={t("thTakeaway")} text={brief.takeaway} />

          {evidenceCount > 0 && (
            <details className="group rounded-xl border border-basira-cream/10 px-4 py-3">
              <summary className="cursor-pointer text-sm font-bold text-basira-cream-dim list-none flex items-center justify-between">
                {t("reportEvidence", { n: evidenceCount })}
                <span className="transition-transform group-open:rotate-180">⌄</span>
              </summary>
              <div className="mt-3">{evidenceList}</div>
            </details>
          )}
          <p className="text-[11px] text-basira-cream-dim/70">
            {brief.generated_at && <><span>{t("aiWrittenOn")} <span dir="ltr">{String(brief.generated_at).slice(0, 10)}</span>. </span></>}
            {t("aiDisclaimerShort")}
          </p>
        </div>
      )}

      {!available && (
        <>
          {evidenceCount > 0 ? evidenceList : <p className="text-sm text-basira-cream-dim">{t("noThesis")}</p>}
          <p className="text-xs text-basira-cream-dim">
            ✦ {t("aiOff")}{" "}
            {isAdmin && <Link to="/admin" className="text-basira-gold font-bold hover:underline">{t("aiOffAdmin")}</Link>}
          </p>
        </>
      )}
    </article>
  );
}
