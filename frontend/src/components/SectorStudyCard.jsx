import { useEffect, useRef, useState } from "react";
import { getSectorStudy } from "../api/market";
import { useLang } from "../i18n/LanguageContext";
import { Takeaway, ThreadSection } from "./Thread";

const B = (v) => (v === null || v === undefined ? "-" : (v / 1e9).toLocaleString("en-US", { maximumFractionDigits: 1, minimumFractionDigits: 1 }));
const P = (v) => (v === null || v === undefined ? "" : `${v > 0 ? "+" : ""}${v.toFixed(1)}%`);
const tone = (v) => (v === null || v === undefined ? "" : v < 0 ? "text-red-300" : "text-emerald-300");
const quarterLabel = (q) => (q ? `${q.slice(4)} ${q.slice(0, 4)}` : "");

// A group of companies (e.g. the big AI spenders) compared on official
// quarterly numbers from SEC filings, with the AI explaining what they show.
// The table always comes from our own calculation; the thread needs a Claude key.
export default function SectorStudyCard({ group = "ai_giants" }) {
  const { t, lang } = useLang();
  const [state, setState] = useState({ loading: true, body: null, error: "" });
  const inflight = useRef("");

  function load(force = false) {
    const key = `${group}|${lang}|${force}`;
    if (inflight.current === key) return;
    inflight.current = key;
    setState((s) => ({ ...s, loading: true, error: "" }));
    getSectorStudy(group, lang, force)
      .then((body) => setState({ loading: false, body, error: body.data ? body.error || "" : t("studyError") }))
      .catch(() => setState({ loading: false, body: null, error: t("studyError") }))
      .finally(() => { inflight.current = ""; });
  }

  useEffect(() => {
    load(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang, group]);

  const data = state.body?.data;
  const brief = state.body?.brief;
  const sources = brief?.sources || {};
  const c = data?.combined;

  return (
    <article className="rounded-[24px] basira-glass shadow-basira p-6 sm:p-7 space-y-5">
      <header className="flex items-start justify-between gap-3">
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
      </header>

      {state.loading && (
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

          {c && (
            <p className="rounded-xl bg-basira-cream/5 border border-basira-cream/10 px-4 py-3 text-sm font-bold">
              {t("studyGrowthLine", { ocf: P(c.ocf_growth), capex: P(c.capex_growth) })}
              <span className="block text-xs font-normal text-basira-cream-dim mt-1">
                {t("studyFcf")}: {t("studyYearAgo")} <span dir="ltr" className={tone(c.fcf_prev)}>{B(c.fcf_prev)}</span>{lang === "ar" ? "، " : ", "}{t("studyNow")} <span dir="ltr" className={tone(c.fcf)}>{B(c.fcf)}</span>
              </span>
            </p>
          )}

          <div className="overflow-x-auto -mx-2">
            <table className="w-full text-xs sm:text-sm tabular-nums">
              <thead>
                <tr className="text-basira-cream-dim text-start">
                  {["studyCompany", "studyRevenue", "studyOcf", "studyCapex", "studyFcf", "studyCapexRev"].map((k) => (
                    <th key={k} className="px-2 py-2 font-bold text-start whitespace-nowrap">{t(k)}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-basira-cream/10">
                {data.companies.map((r) => (
                  <tr key={r.ticker} className={r.core ? "" : "opacity-80"}>
                    <td className="px-2 py-2 whitespace-nowrap">
                      <a href={r.filings_url} target="_blank" rel="noopener noreferrer" className="font-bold hover:text-basira-gold" dir="ltr">{r.ticker}</a>
                      {!r.core && <span className="block text-[10px] text-basira-cream-dim">{t("studyNotInTotal")}</span>}
                    </td>
                    <td className="px-2 py-2" dir="ltr">{B(r.revenue)} <span className={tone(r.revenue_growth)}>{P(r.revenue_growth)}</span></td>
                    <td className="px-2 py-2" dir="ltr">{B(r.ocf)} <span className={tone(r.ocf_growth)}>{P(r.ocf_growth)}</span></td>
                    <td className="px-2 py-2" dir="ltr">{B(r.capex)} <span className="text-amber-300">{P(r.capex_growth)}</span></td>
                    <td className={`px-2 py-2 font-bold ${tone(r.fcf)}`} dir="ltr">{B(r.fcf)}</td>
                    <td className="px-2 py-2" dir="ltr">{r.capex_to_revenue?.toFixed(1)}%</td>
                  </tr>
                ))}
                {c && (
                  <tr className="font-black border-t-2 border-basira-gold/40">
                    <td className="px-2 py-2">{t("studyTotal")}</td>
                    <td className="px-2 py-2" dir="ltr">{B(c.revenue)} <span className={tone(c.revenue_growth)}>{P(c.revenue_growth)}</span></td>
                    <td className="px-2 py-2" dir="ltr">{B(c.ocf)} <span className={tone(c.ocf_growth)}>{P(c.ocf_growth)}</span></td>
                    <td className="px-2 py-2" dir="ltr">{B(c.capex)} <span className="text-amber-300">{P(c.capex_growth)}</span></td>
                    <td className={`px-2 py-2 ${tone(c.fcf)}`} dir="ltr">{B(c.fcf)}</td>
                    <td className="px-2 py-2" dir="ltr">{c.capex_to_revenue?.toFixed(1)}%</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <p className="text-[11px] text-basira-cream-dim">{t("studyBillions")}</p>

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
