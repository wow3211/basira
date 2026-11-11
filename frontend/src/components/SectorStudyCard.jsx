import { useEffect, useRef, useState } from "react";
import { getSectorStudy, getStudyGroups } from "../api/market";
import { useLang } from "../i18n/LanguageContext";
import { Takeaway, ThreadSection } from "./Thread";

const B = (v) => (v === null || v === undefined ? "-" : (v / 1e9).toLocaleString("en-US", { maximumFractionDigits: 1, minimumFractionDigits: 1 }));
const P = (v) => (v === null || v === undefined ? "" : `${v > 0 ? "+" : ""}${v.toFixed(1)}%`);
const R = (v) => (v === null || v === undefined ? "-" : `${v.toFixed(1)}%`);
const tone = (v) => (v === null || v === undefined ? "" : v < 0 ? "text-red-300" : "text-emerald-300");
const quarterLabel = (q) => (q ? `${q.slice(4)} ${q.slice(0, 4)}` : "");
const STORE_KEY = "basira_study_choice";

function remembered() {
  try {
    return JSON.parse(localStorage.getItem(STORE_KEY)) || null;
  } catch {
    return null;
  }
}

// Table columns; a column whose values are all missing (e.g. capex for banks) is hidden.
const COLUMNS = [
  { key: "revenue", label: "studyRevenue", cell: (r) => <>{B(r.revenue)} <span className={tone(r.revenue_growth)}>{P(r.revenue_growth)}</span></> },
  { key: "net_income", label: "studyNetIncome", cell: (r) => <>{B(r.net_income)} <span className={tone(r.net_income_growth)}>{P(r.net_income_growth)}</span></> },
  { key: "net_margin", label: "studyMargin", cell: (r) => R(r.net_margin) },
  { key: "ocf", label: "studyOcf", cash: true, cell: (r) => <>{B(r.ocf)} <span className={tone(r.ocf_growth)}>{P(r.ocf_growth)}</span></> },
  { key: "capex", label: "studyCapex", cash: true, cell: (r) => <>{B(r.capex)} <span className="text-amber-300">{P(r.capex_growth)}</span></> },
  { key: "fcf", label: "studyFcf", cash: true, bold: true, toneKey: "fcf", cell: (r) => B(r.fcf) },
  { key: "capex_to_revenue", label: "studyCapexRev", cash: true, cell: (r) => R(r.capex_to_revenue) },
];

// Companies compared on official quarterly numbers from SEC filings. The
// reader picks any ready-made sector group or types their own 2-6 US tickers.
export default function SectorStudyCard() {
  const { t, lang } = useLang();
  const saved = remembered();
  const [groups, setGroups] = useState([]);
  const [choice, setChoice] = useState(saved || { group: "ai_giants" });
  const [custom, setCustom] = useState(saved?.tickers || "");
  const [state, setState] = useState({ loading: true, body: null, error: "" });
  const inflight = useRef("");

  useEffect(() => {
    getStudyGroups(lang).then(setGroups).catch(() => setGroups([]));
  }, [lang]);

  function load(force = false) {
    if (!choice.group && !choice.tickers) {
      setState({ loading: false, body: null, error: "" });
      return;
    }
    const key = `${choice.group || ""}|${choice.tickers || ""}|${lang}|${force}`;
    if (inflight.current === key) return;
    inflight.current = key;
    setState((s) => ({ ...s, loading: true, error: "" }));
    getSectorStudy(choice, lang, force)
      .then((body) => setState({ loading: false, body, error: body.data ? body.error || "" : body.error || t("studyError") }))
      .catch((err) => setState((s) => err.response?.status === 429
        ? { loading: false, body: s.body, error: t("errLimit") }
        : { loading: false, body: null, error: err.response?.data?.detail || t("studyError") }))
      .finally(() => { inflight.current = ""; });
  }

  useEffect(() => {
    load(false);
    try { localStorage.setItem(STORE_KEY, JSON.stringify(choice)); } catch { /* ignore */ }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang, choice.group, choice.tickers]);

  function pick(e) {
    const v = e.target.value;
    if (v === "__custom") setChoice({ group: null, tickers: custom || "" });
    else setChoice({ group: v });
  }

  function submitCustom(e) {
    e.preventDefault();
    const list = custom.toUpperCase().split(/[\s,،]+/).filter(Boolean).slice(0, 6).join(",");
    setCustom(list);
    setChoice({ group: null, tickers: list });
  }

  const data = state.body?.data;
  const brief = state.body?.brief;
  const sources = brief?.sources || {};
  const c = data?.combined;
  const rows = data ? [...data.companies, ...(c ? [{ ...c, ticker: "__total" }] : [])] : [];
  const profit = data?.focus === "profit";
  const cols = COLUMNS.filter((col) => !(profit && col.cash) && rows.some((r) => r[col.key] !== null && r[col.key] !== undefined));
  const isCustom = !choice.group;

  return (
    <article className="rounded-[24px] basira-glass shadow-basira p-6 sm:p-7 space-y-5">
      <header className="space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-[.18em] text-emerald-300 font-bold">{t("studyTag")}</p>
            <h2 className="text-xl font-black mt-1">{data?.title?.[lang] || ""}</h2>
            {data && (
              <p className="text-xs text-basira-cream-dim mt-1">
                {t("studyQuarter")} <b dir="ltr">{quarterLabel(data.quarter)}</b> {t("studyVs")} <span dir="ltr">{quarterLabel(data.prev_quarter)}</span>
              </p>
            )}
          </div>
          {data && !state.loading && (
            <button onClick={() => load(true)} title={t("aiRegenerate")} aria-label={t("aiRegenerate")}
              className="w-8 h-8 rounded-lg border border-basira-cream/20 text-basira-cream-dim hover:bg-basira-cream/10 grid place-items-center shrink-0">
              <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v4h-4" /></svg>
            </button>
          )}
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <label className="min-w-[220px] flex-1 max-w-sm">
            <span className="block text-xs text-basira-cream-dim mb-1">{t("studyPick")}</span>
            <select id="study-group" value={isCustom ? "__custom" : choice.group} onChange={pick}
              className="w-full rounded-xl bg-basira-navy border border-basira-cream/15 px-3 py-2.5 text-sm">
              {groups.map((g) => <option key={g.key} value={g.key}>{g.sector_label} · {g.title}</option>)}
              <option value="__custom">{t("studyCustom")}</option>
            </select>
          </label>
          {isCustom && (
            <form onSubmit={submitCustom} className="flex flex-1 min-w-[240px] gap-2">
              <input id="study-tickers" value={custom} onChange={(e) => setCustom(e.target.value)} placeholder="NVDA, AMD, INTC" dir="ltr"
                className="flex-1 min-w-0 rounded-xl bg-basira-navy border border-basira-cream/15 px-3 py-2.5 text-sm" />
              <button type="submit" className="px-4 rounded-xl bg-basira-gold text-basira-ink font-bold text-sm">{t("studyCompare")}</button>
            </form>
          )}
        </div>
        {isCustom && <p className="text-[11px] text-basira-cream-dim">{t("studyCustomHint")}</p>}
      </header>

      {state.loading && (isCustom ? choice.tickers : true) && (
        <div className="space-y-3" aria-live="polite">
          <p className="text-sm text-emerald-300">{t("studyLoading")}</p>
          {[90, 70, 80].map((w) => <div key={w} className="h-3 rounded bg-basira-cream/10 animate-pulse" style={{ width: `${w}%` }} />)}
        </div>
      )}
      {state.error && !state.loading && <p className="text-sm text-red-300">{state.error}</p>}
      {data?.stale && !state.loading && <p className="text-xs text-amber-300">{t("studyStale")}</p>}

      {data && !state.loading && (
        <>
          {brief?.hook && <p className="text-xl font-black leading-snug text-basira-gold">{brief.hook}</p>}
          {brief?.what_happening && <p className="text-sm leading-7 text-basira-cream/90">{brief.what_happening}</p>}

          {c && (profit ? c.net_income_growth !== null : c.capex_growth !== null && c.ocf_growth !== null) && (
            <p className="rounded-xl bg-basira-cream/5 border border-basira-cream/10 px-4 py-3 text-sm font-bold">
              {profit
                ? t("studyProfitLine", { ni: P(c.net_income_growth), rev: P(c.revenue_growth) })
                : t("studyGrowthLine", { ocf: P(c.ocf_growth), capex: P(c.capex_growth) })}
              {!profit && c.fcf !== null && (
                <span className="block text-xs font-normal text-basira-cream-dim mt-1">
                  {t("studyFcf")}: {t("studyYearAgo")} <span dir="ltr" className={tone(c.fcf_prev)}>{B(c.fcf_prev)}</span>{lang === "ar" ? "، " : ", "}{t("studyNow")} <span dir="ltr" className={tone(c.fcf)}>{B(c.fcf)}</span>
                </span>
              )}
            </p>
          )}

          <div className="overflow-x-auto -mx-2">
            <table className="w-full text-xs sm:text-sm tabular-nums">
              <thead>
                <tr className="text-basira-cream-dim">
                  <th className="px-2 py-2 font-bold text-start whitespace-nowrap">{t("studyCompany")}</th>
                  {cols.map((col) => <th key={col.key} className="px-2 py-2 font-bold text-start whitespace-nowrap">{t(col.label)}</th>)}
                </tr>
              </thead>
              <tbody className="divide-y divide-basira-cream/10">
                {rows.map((r) => {
                  const total = r.ticker === "__total";
                  return (
                    <tr key={r.ticker} className={total ? "font-black border-t-2 border-basira-gold/40" : r.in_total === false ? "opacity-80" : ""}>
                      <td className="px-2 py-2 whitespace-nowrap">
                        {total ? t("studyTotal") : r.filings_url
                          ? <a href={r.filings_url} target="_blank" rel="noopener noreferrer" className="font-bold hover:text-basira-gold" dir="ltr" title={r.name}>{r.ticker}</a>
                          : <b dir="ltr" title={r.name}>{r.ticker}</b>}
                        {!total && r.in_total === false && (
                          <span className="block text-[10px] text-basira-cream-dim">{r.quarter !== data.quarter ? t("studyOwnQuarter", { q: quarterLabel(r.quarter) }) : t("studyNotInTotal")}</span>
                        )}
                      </td>
                      {cols.map((col) => (
                        <td key={col.key} className={`px-2 py-2 ${col.bold && !total ? "font-bold" : ""} ${col.toneKey ? tone(r[col.toneKey]) : ""}`} dir="ltr">{col.cell(r)}</td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="text-[11px] text-basira-cream-dim">{t("studyBillions")}</p>
          {data.missing?.length > 0 && <p className="text-[11px] text-amber-300">{t("studyMissing", { list: data.missing.join(", ") })}</p>}

          {brief && (
            <div className="space-y-5">
              <ThreadSection title={t("studyNumbers")} points={brief.numbers} sources={sources} accent="bg-emerald-400" />
              <ThreadSection title={t("studyReveal")} points={brief.reveal} sources={sources} accent="bg-basira-gold" />
              <ThreadSection title={t("studyStandouts")} points={brief.standouts} sources={sources} accent="bg-sky-400" />
              <Takeaway label={t("thTakeaway")} text={brief.takeaway} />
            </div>
          )}
          {!brief && state.body?.available === false && <p className="text-xs text-basira-cream-dim">{t("studyNoAi")}</p>}
          <p className="text-[11px] text-basira-cream-dim/70">{t("studySource")} {t("aiDisclaimerShort")}</p>
        </>
      )}
    </article>
  );
}
