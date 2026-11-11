import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { askAdvisor, deleteAdvisorCall, getAdvisorCalls, getInvestorLenses } from "../api/advisor";
import { LensPanel } from "../components/InvestorLenses";
import { useLang } from "../i18n/LanguageContext";
import { ThreadSection } from "../components/Thread";

const STANCE = {
  buy: "bg-emerald-400/15 text-emerald-300 border-emerald-400/30",
  hold: "bg-amber-400/15 text-amber-300 border-amber-400/30",
  avoid: "bg-red-400/15 text-red-300 border-red-400/30",
};
const pct = (v) => (v === null || v === undefined ? "-" : `${v > 0 ? "+" : ""}${v.toFixed(1)}%`);
const tone = (v) => (v === null || v === undefined ? "" : v < 0 ? "text-red-300" : v > 0 ? "text-emerald-300" : "");
const money = (v) => (v === null || v === undefined ? "-" : v.toLocaleString("en-US", { maximumFractionDigits: 2 }));

function CallCard({ call, t, lang }) {
  return (
    <article className="rounded-[24px] basira-glass shadow-basira p-6 space-y-4">
      <header className="flex flex-wrap items-center gap-3">
        <Link to={`/dashboard?ticker=${encodeURIComponent(call.ticker)}`} className="text-xl font-black hover:text-basira-gold" dir="ltr">{call.ticker}</Link>
        <span className={`px-3 py-1 rounded-full border font-black ${STANCE[call.stance]}`}>{t(`advStance_${call.stance}`)}</span>
        <span className="text-xs text-basira-cream-dim">{t(`advConf_${call.confidence}`)} · {t("advMonths", { n: call.horizon_months })}</span>
      </header>
      {call.summary && <p className="text-sm leading-7">{call.summary}</p>}
      <ThreadSection title={t("advReasons")} points={call.reasons} sources={call.sources} accent="bg-emerald-400" />
      <ThreadSection title={t("advRisks")} points={call.risks} sources={call.sources} accent="bg-red-400" />
      {call.change_mind && <p className="text-sm"><b className="text-basira-gold">{t("advChange")} </b>{call.change_mind}</p>}
      <LensPanel lenses={call.lenses} views={call.lens_views} sources={call.sources} t={t} lang={lang} />
    </article>
  );
}

// Admin-only lab: ask the AI for a buy / hold / avoid opinion, store it with
// that day's price, and watch how each opinion performs against the market.
export default function Advisor() {
  const { t, lang } = useLang();
  const [ticker, setTicker] = useState("");
  const [horizon, setHorizon] = useState(6);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [latest, setLatest] = useState(null);
  const [history, setHistory] = useState(null);
  const [lensOnly, setLensOnly] = useState(null);

  const reload = () => getAdvisorCalls().then(setHistory).catch(() => setHistory({ calls: [], summary: null }));
  useEffect(() => { reload(); }, []);

  async function submit(e) {
    e.preventDefault();
    if (!ticker.trim() || busy) return;
    setBusy(true); setError(""); setLatest(null);
    try {
      setLatest(await askAdvisor(ticker.trim(), horizon, lang));
      reload();
    } catch (err) {
      setError(err.response?.data?.detail || t("aiError"));
    } finally {
      setBusy(false);
    }
  }

  async function checkLenses() {
    if (!ticker.trim() || busy) return;
    setError(""); setLensOnly(null);
    try {
      setLensOnly(await getInvestorLenses(ticker.trim()));
    } catch (err) {
      setError(err.response?.data?.detail || t("aiError"));
    }
  }

  async function remove(id) {
    await deleteAdvisorCall(id);
    if (latest?.id === id) setLatest(null);
    reload();
  }

  const s = history?.summary;

  return (
    <div className="max-w-5xl mx-auto px-6 py-10 space-y-6">
      <header className="space-y-2">
        <h1 className="text-3xl font-black">{t("advTitle")}</h1>
        <p className="text-basira-cream-dim leading-7 max-w-3xl">{t("advIntro")}</p>
        <p className="text-xs rounded-lg border border-amber-400/30 bg-amber-400/10 text-amber-200 px-3 py-2 inline-block">{t("advWarning")}</p>
      </header>

      <p className="text-sm"><Link to="/investors" className="font-bold text-basira-gold hover:underline">{t("advSchoolLink")}</Link></p>

      <>
      <form onSubmit={submit} className="rounded-[24px] basira-glass p-5 flex flex-wrap items-end gap-3">
        <label className="flex-1 min-w-[200px]">
          <span className="block text-xs text-basira-cream-dim mb-1">{t("advTicker")}</span>
          <input id="adv-ticker" value={ticker} onChange={(e) => setTicker(e.target.value)} placeholder="AAPL / 2222.SR" dir="ltr"
            className="w-full rounded-xl bg-basira-navy border border-basira-cream/15 px-4 py-3 focus:outline-none focus:border-basira-cream/45" />
        </label>
        <label>
          <span className="block text-xs text-basira-cream-dim mb-1">{t("advHorizon")}</span>
          <select id="adv-horizon" value={horizon} onChange={(e) => setHorizon(Number(e.target.value))}
            className="rounded-xl bg-basira-navy border border-basira-cream/15 px-4 py-3">
            {[3, 6, 12].map((n) => <option key={n} value={n}>{t("advMonths", { n })}</option>)}
          </select>
        </label>
        <button type="submit" disabled={busy} className="px-6 py-3 rounded-xl bg-basira-gold text-basira-ink font-black disabled:opacity-50">
          {busy ? t("advAsking") : t("advAsk")}
        </button>
        <button type="button" onClick={checkLenses} disabled={busy} className="px-4 py-3 rounded-xl border border-basira-cream/20 font-bold text-sm hover:bg-basira-cream/10 disabled:opacity-50">
          {t("advLensesBtn")}
        </button>
      </form>
      {error && <p className="text-sm text-red-300">{error}</p>}
      {lensOnly && !latest && (
        <article className="rounded-[24px] basira-glass shadow-basira p-6 space-y-3">
          <h2 className="text-xl font-black" dir="ltr">{lensOnly.ticker} <span className="text-sm text-basira-cream-dim font-normal">· {lensOnly.name}</span></h2>
          <LensPanel lenses={lensOnly} t={t} lang={lang} />
        </article>
      )}
      {latest && <CallCard call={latest} t={t} lang={lang} />}

      <section className="rounded-[24px] basira-glass shadow-basira p-6 space-y-4">
        <h2 className="text-xl font-black">{t("advHistory")}</h2>
        {s && s.total > 0 && (
          <div className="flex flex-wrap gap-3 text-sm">
            <span className="px-3 py-1.5 rounded-lg bg-basira-cream/5">{t("advSummary", { total: s.total, finished: s.finished, correct: s.correct })}</span>
            <span className="px-3 py-1.5 rounded-lg bg-basira-cream/5">{t("advHitRate")}: <b dir="ltr">{s.hit_rate === null ? "-" : `${s.hit_rate.toFixed(0)}%`}</b></span>
            <span className="px-3 py-1.5 rounded-lg bg-basira-cream/5">{t("advAvgBuy")}: <b dir="ltr" className={tone(s.avg_buy_return)}>{pct(s.avg_buy_return)}</b></span>
          </div>
        )}
        {s && !s.benchmark_loaded && s.total > 0 && <p className="text-xs text-basira-cream-dim">{t("advNoBench")}</p>}
        {history && history.calls.length === 0 && <p className="text-sm text-basira-cream-dim">{t("advEmpty")}</p>}
        {history && history.calls.length > 0 && (
          <div className="overflow-x-auto -mx-2">
            <table className="w-full text-sm tabular-nums">
              <thead>
                <tr className="text-basira-cream-dim">
                  {["advCol_date", "", "advCol_stance", "advCol_entry", "advCol_now", "advCol_return", "advCol_vs", "advCol_result", ""].map((k, i) => (
                    <th key={i} className="px-2 py-2 text-start font-bold whitespace-nowrap">{k ? t(k) : ""}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-basira-cream/10">
                {history.calls.map((c) => (
                  <tr key={c.id}>
                    <td className="px-2 py-2 whitespace-nowrap" dir="ltr">{c.entry_date}</td>
                    <td className="px-2 py-2 font-bold" dir="ltr">
                      <Link to={`/dashboard?ticker=${encodeURIComponent(c.ticker)}`} className="hover:text-basira-gold">{c.ticker}</Link>
                    </td>
                    <td className="px-2 py-2"><span className={`px-2 py-0.5 rounded-full border text-xs font-bold ${STANCE[c.stance]}`}>{t(`advStance_${c.stance}`)}</span></td>
                    <td className="px-2 py-2" dir="ltr">{money(c.entry_price)}</td>
                    <td className="px-2 py-2" dir="ltr">{money(c.price_now)}</td>
                    <td className={`px-2 py-2 font-bold ${tone(c.return_pct)}`} dir="ltr">{pct(c.return_pct)}</td>
                    <td className={`px-2 py-2 ${tone(c.excess_pct)}`} dir="ltr">{pct(c.excess_pct)}</td>
                    <td className="px-2 py-2 whitespace-nowrap">
                      {c.correct === null ? <span className="text-basira-cream-dim text-xs">{t("advOpen", { date: c.due_date })}</span>
                        : c.correct ? <b className="text-emerald-300">{t("advRight")}</b> : <b className="text-red-300">{t("advWrong")}</b>}
                    </td>
                    <td className="px-2 py-2">
                      <button onClick={() => remove(c.id)} className="text-xs text-basira-cream-dim hover:text-red-300">{t("advDelete")}</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="text-[11px] text-basira-cream-dim">{t("advPriceNote")}</p>
      </section>
      </>
    </div>
  );
}
