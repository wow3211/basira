import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { getBrief } from "../api/assets";
import { useAuth } from "../context/AuthContext";
import { useLang } from "../i18n/LanguageContext";

const RISK_STYLE = {
  Low: "bg-green-500/15 text-green-300 border-green-400/30",
  Medium: "bg-yellow-500/15 text-yellow-300 border-yellow-400/30",
  High: "bg-red-500/15 text-red-300 border-red-400/30",
};
const RISK_KEY = { Low: "riskLow", Medium: "riskMedium", High: "riskHigh" };

const SECTIONS = [
  { key: "strengths", label: "reportStrengths", icon: "✓", tone: "text-green-300", dot: "bg-green-400" },
  { key: "risks", label: "reportRisks", icon: "!", tone: "text-red-300", dot: "bg-red-400" },
  { key: "why_price", label: "reportWhyPrice", icon: "?", tone: "text-basira-gold", dot: "bg-basira-gold" },
  { key: "plans", label: "aiPlans", icon: "→", tone: "text-sky-300", dot: "bg-sky-400" },
];

// Small numbered chips: news links open the article; F/V/H/P name the data used.
function Sources({ ids, sources }) {
  const { t } = useLang();
  if (!ids?.length) return null;
  return (
    <span className="inline-flex flex-wrap gap-1 ms-1 align-middle">
      {ids.map((id) => {
        const src = sources?.[id];
        if (id.startsWith("N") && src?.url) {
          return (
            <a key={id} href={src.url} target="_blank" rel="noopener noreferrer" title={`${src.headline} — ${src.source}, ${src.date}`}
              className="text-[10px] leading-4 px-1.5 rounded bg-basira-gold/15 text-basira-gold font-bold hover:bg-basira-gold/30">
              {id.slice(1)}
            </a>
          );
        }
        const label = { F: t("aiSrcF"), V: t("aiSrcV"), P: t("aiSrcP"), H: t("aiSrcH") }[id];
        return label ? (
          <span key={id} className="text-[10px] leading-4 px-1.5 rounded bg-basira-cream/10 text-basira-cream-dim">{label}</span>
        ) : null;
      })}
    </span>
  );
}

function Section({ section, points, sources }) {
  const { t } = useLang();
  if (!points?.length) return null;
  return (
    <div className="rounded-xl bg-basira-navy p-4 sm:p-5">
      <p className={`flex items-center gap-2 text-sm font-black mb-3 ${section.tone}`}>
        <span className="w-6 h-6 rounded-full bg-basira-cream/5 border border-current grid place-items-center text-xs">{section.icon}</span>
        {t(section.label)}
      </p>
      <ul className="space-y-3">
        {points.map((p, i) => (
          <li key={i} className="flex gap-2.5">
            <span className={`mt-2 w-1.5 h-1.5 rounded-full shrink-0 ${section.dot}`} />
            <p className="text-sm leading-6 text-basira-cream/90">
              {p.title && <b className="text-basira-cream">{p.title}: </b>}
              {p.text}
              <Sources ids={p.sources} sources={sources} />
            </p>
          </li>
        ))}
      </ul>
    </div>
  );
}

// One report: Claude's short brief on top, the calculated XAI evidence
// (ratios + strongest news) one click away underneath. Without an AI key it
// shows the calculated evidence directly.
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
      .catch(() => setState((s) => ({ ...s, loading: false, error: t("aiError") })))
      .finally(() => { inflight.current = ""; });
  }

  useEffect(() => {
    setState({ loading: false, data: null, error: "" });
    if (available) load(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ticker, lang, available]);

  const brief = state.data?.brief;
  const hasBrief = brief && brief.version >= 3 && !state.loading;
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
    <div className="rounded-2xl border border-basira-gold/25 bg-basira-navy-light p-5 sm:p-7 space-y-5">
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <h2 className="text-xl font-black">{t("reportTitle")}</h2>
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
      </div>

      {state.loading && (
        <div className="space-y-3" aria-live="polite">
          <p className="text-sm text-basira-gold">✦ {t("aiLoading")}</p>
          {[85, 95, 70].map((w) => <div key={w} className="h-3 rounded bg-basira-cream/10 animate-pulse" style={{ width: `${w}%` }} />)}
        </div>
      )}
      {state.error && !state.loading && <p className="text-sm text-red-300">{state.error}</p>}

      {hasBrief && (
        <>
          {brief.summary && (
            <p className="text-base sm:text-lg font-bold leading-8 border-s-4 border-basira-gold ps-4">{brief.summary}</p>
          )}
          <div className="grid md:grid-cols-2 gap-3">
            {SECTIONS.map((section) => (
              <Section key={section.key} section={section} points={brief[section.key]} sources={sources} />
            ))}
          </div>
          {evidenceCount > 0 && (
            <details className="group rounded-xl border border-basira-cream/10 px-4 py-3">
              <summary className="cursor-pointer text-sm font-bold text-basira-cream-dim list-none flex items-center justify-between">
                {t("reportEvidence", { n: evidenceCount })}
                <span className="transition-transform group-open:rotate-180">⌄</span>
              </summary>
              <div className="mt-3">{evidenceList}</div>
            </details>
          )}
          <p className="text-[11px] text-basira-cream-dim/70">{t("aiDisclaimerShort")}</p>
        </>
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
    </div>
  );
}
