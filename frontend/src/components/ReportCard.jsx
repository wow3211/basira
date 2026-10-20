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

function SourceChips({ ids, sources }) {
  const { t } = useLang();
  if (!ids?.length) return null;
  return (
    <span className="inline-flex flex-wrap gap-1 ms-1.5 align-middle">
      {ids.map((id) => {
        const src = sources?.[id];
        if (id.startsWith("N") && src?.url) {
          return (
            <a key={id} href={src.url} target="_blank" rel="noopener noreferrer" title={`${src.headline} — ${src.source}, ${src.date}`}
              className="text-[11px] px-1.5 py-0.5 rounded-md bg-basira-gold/15 text-basira-gold font-bold hover:bg-basira-gold/25">
              {id.slice(1)}
            </a>
          );
        }
        const label = { F: t("aiSrcF"), V: t("aiSrcV"), P: t("aiSrcP"), H: t("aiSrcH") }[id] || id;
        return <span key={id} className="text-[11px] px-1.5 py-0.5 rounded-md bg-basira-cream/10 text-basira-cream-dim">{label}</span>;
      })}
    </span>
  );
}

// Rule-based evidence (ratio / news) in the same list as the AI's points,
// tagged so the reader can tell a calculated fact from an AI explanation.
function Item({ children, tag }) {
  return (
    <li className="text-sm leading-7 text-basira-cream/90 flex gap-2">
      <span className="mt-2.5 w-1.5 h-1.5 rounded-full bg-current opacity-50 shrink-0" />
      <span className="min-w-0">
        {tag && <span className="text-[10px] font-bold uppercase tracking-wide me-1.5 px-1.5 py-0.5 rounded bg-basira-cream/10 text-basira-cream-dim">{tag}</span>}
        {children}
      </span>
    </li>
  );
}

// One report: the XAI thesis (ratios + news evidence) and Claude's brief,
// merged. Works without AI too - it then shows the calculated evidence only.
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
  const sources = brief?.sources || {};
  const strengths = thesis?.strengths || [];
  const risks = thesis?.risks || [];
  const evidenceDir = (s) => (s.startsWith('"') ? "ltr" : undefined);

  return (
    <div className="rounded-2xl border border-basira-gold/25 bg-basira-navy-light p-6 sm:p-8 space-y-6">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h2 className="text-xl font-black">{t("reportTitle")}</h2>
          <p className="text-xs text-basira-cream-dim mt-1">{available ? t("reportSubAi") : t("reportSub")}</p>
        </div>
        <div className="flex items-center gap-2">
          {thesis && (
            <>
              <span className="text-xs text-basira-cream-dim">{t("overall")}</span>
              <span className={`text-xs px-2.5 py-1 rounded-full border font-bold ${RISK_STYLE[thesis.overall_assessment] || ""}`}>
                {t(RISK_KEY[thesis.overall_assessment] || "riskMedium")}
              </span>
            </>
          )}
          {brief && !state.loading && (
            <button onClick={() => load(true)} className="text-xs px-3 py-1.5 rounded-lg border border-basira-cream/20 text-basira-cream-dim hover:bg-basira-cream/10">
              {t("aiRegenerate")}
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

      {brief?.summary && !state.loading && <p className="text-[15px] leading-8 text-basira-cream/95">{brief.summary}</p>}

      {brief?.price_explanation && !state.loading && (
        <div className="rounded-xl border border-basira-gold/30 bg-basira-gold/10 p-5">
          <p className="text-sm font-black text-basira-gold mb-2">✦ {t("reportWhyPrice")}</p>
          <p className="text-sm leading-8 text-basira-cream/95">
            {brief.price_explanation.text}
            <SourceChips ids={brief.price_explanation.sources} sources={sources} />
          </p>
        </div>
      )}

      <div className="grid md:grid-cols-2 gap-4">
        <div className="rounded-xl bg-basira-navy p-5">
          <p className="text-sm font-bold text-green-300 mb-3">✓ {t("reportStrengths")}</p>
          <ul className="space-y-1.5">
            {strengths.map((s, i) => (
              <Item key={`s${i}`} tag={t("reportTagEvidence")}><span dir={evidenceDir(s)}>{s}</span></Item>
            ))}
            {!state.loading && brief?.value_drivers?.map((p, i) => (
              <Item key={`d${i}`} tag="AI">{p.text}<SourceChips ids={p.sources} sources={sources} /></Item>
            ))}
            {strengths.length === 0 && !brief?.value_drivers?.length && <p className="text-xs text-basira-cream-dim/70">{t("aiNone")}</p>}
          </ul>
        </div>
        <div className="rounded-xl bg-basira-navy p-5">
          <p className="text-sm font-bold text-red-300 mb-3">⚠ {t("reportRisks")}</p>
          <ul className="space-y-1.5">
            {risks.map((r, i) => (
              <Item key={`r${i}`} tag={t("reportTagEvidence")}><span dir={evidenceDir(r)}>{r}</span></Item>
            ))}
            {!state.loading && brief?.challenges?.map((p, i) => (
              <Item key={`c${i}`} tag="AI">{p.text}<SourceChips ids={p.sources} sources={sources} /></Item>
            ))}
            {risks.length === 0 && !brief?.challenges?.length && <p className="text-xs text-basira-cream-dim/70">{t("aiNone")}</p>}
          </ul>
        </div>
      </div>

      {brief && !state.loading && (
        <div className="rounded-xl bg-basira-navy p-5">
          <p className="text-sm font-bold text-basira-gold mb-3">{t("aiPlans")}</p>
          {brief.future_plans?.length ? (
            <ul className="space-y-1.5">
              {brief.future_plans.map((p, i) => (
                <Item key={i} tag="AI">{p.text}<SourceChips ids={p.sources} sources={sources} /></Item>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-basira-cream-dim/70">{t("aiNone")}</p>
          )}
        </div>
      )}

      {!available && (
        <p className="text-xs text-basira-cream-dim">
          ✦ {t("aiOff")}{" "}
          {isAdmin && <Link to="/admin" className="text-basira-gold font-bold hover:underline">{t("aiOffAdmin")}</Link>}
        </p>
      )}
      {brief && <p className="text-[11px] text-basira-cream-dim/70 leading-5">{t("aiDisclaimer")}</p>}
    </div>
  );
}
