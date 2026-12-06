import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { getLeaders } from "../api/market";
import { useAuth } from "../context/AuthContext";
import { useLang } from "../i18n/LanguageContext";

const PERIODS = ["1m", "3m", "ytd", "1y"];

const pct = (v) => (v === null || v === undefined ? "-" : `${v > 0 ? "+" : ""}${v.toFixed(1)}%`);
const tone = (v) => (v === null || v === undefined ? "" : v < 0 ? "text-red-300" : v > 0 ? "text-green-300" : "");
const money = (v) => (v === null || v === undefined ? "-" : `$${v.toLocaleString("en-US", { maximumFractionDigits: 2, minimumFractionDigits: 2 })}`);

function SectorTable({ s, t }) {
  const top = Math.max(1, ...s.items.map((r) => Math.abs(r.change_pct)));
  return (
    <article className="leaders-card rounded-[24px] basira-glass shadow-basira p-5 sm:p-6">
      <header className="flex items-baseline justify-between gap-3 mb-3 print:block print:mb-1">
        <h2 className="text-lg font-black">{s.label}</h2>
        <p className="text-xs text-basira-cream-dim">
          {t("ldAvg")}: <span className={`font-bold ${tone(s.average_pct)}`} dir="ltr">{pct(s.average_pct)}</span>
          <span className="mx-1">·</span>{t("ldCovered", { n: s.covered, total: s.universe })}
        </p>
      </header>
      {s.items.length === 0 ? (
        <p className="text-sm text-basira-cream-dim">{t("ldNoData")}</p>
      ) : (
        <table className="w-full text-sm">
          <thead>
            <tr className="text-[11px] text-basira-cream-dim text-start">
              <th className="text-start font-bold pb-1 w-7">#</th>
              <th className="text-start font-bold pb-1">{t("ldCompany")}</th>
              <th className="text-start font-bold pb-1 w-[38%]">{t("ldChange")}</th>
              <th className="text-end font-bold pb-1">{t("ldPrice")}</th>
            </tr>
          </thead>
          <tbody>
            {s.items.map((r) => (
              <tr key={r.ticker} className="border-t border-basira-cream/10">
                <td className="py-1.5 tabular-nums text-basira-cream-dim">{r.rank}</td>
                <td className="leaders-co py-1.5">
                  <Link to={`/dashboard?ticker=${encodeURIComponent(r.ticker)}`} className="hover:text-basira-gold" dir="ltr">
                    <span className="font-bold">{r.ticker}</span>{" "}
                    <span className="leaders-name text-xs text-basira-cream-dim">{r.name}</span>
                  </Link>
                </td>
                <td className="py-1.5">
                  <div className="flex items-center gap-2">
                    <span className={`font-bold tabular-nums w-16 ${tone(r.change_pct)}`} dir="ltr">{pct(r.change_pct)}</span>
                    <span className="flex-1 h-1.5 rounded-full bg-basira-cream/10 overflow-hidden hidden sm:block print:hidden" aria-hidden="true">
                      <span className={`block h-full rounded-full ${r.change_pct < 0 ? "bg-red-400" : "bg-basira-gold"}`}
                        style={{ width: `${Math.max(3, (Math.abs(r.change_pct) / top) * 100)}%` }} />
                    </span>
                  </div>
                </td>
                <td className="py-1.5 text-end tabular-nums" dir="ltr">{money(r.price)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </article>
  );
}

// Top performers: the ten best-performing stocks of each US sector over the
// period the user picks, ready to save as a PDF (the browser's print dialog).
export default function Leaders() {
  const { t, lang } = useLang();
  const { isAdmin } = useAuth();
  const [period, setPeriod] = useState(() => {
    try { return localStorage.getItem("basira_leaders_period") || "1y"; } catch { return "1y"; }
  });
  const [sector, setSector] = useState("all");
  const [state, setState] = useState({ loading: true, body: null, error: "" });
  const timer = useRef(null);

  function load(force = false) {
    clearTimeout(timer.current);
    if (!state.body) setState((s) => ({ ...s, loading: true }));
    getLeaders(period, lang, force)
      .then((body) => {
        setState({ loading: false, body, error: "" });
        if (body.status === "building" || body.refreshing) timer.current = setTimeout(() => load(false), 10000);
      })
      .catch(() => setState((s) => ({ loading: false, body: s.body, error: t("ldError") })));
  }

  useEffect(() => {
    load(false);
    return () => clearTimeout(timer.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [period, lang]);

  function choosePeriod(p) {
    setPeriod(p);
    try { localStorage.setItem("basira_leaders_period", p); } catch { /* ignore */ }
  }

  const body = state.body;
  const all = body?.sectors || [];
  const shown = sector === "all" ? all : all.filter((s) => s.key === sector);
  const builtAt = body?.built_at ? new Date(body.built_at) : null;
  const priceDate = all.flatMap((s) => s.items.map((r) => r.price_date)).sort().pop();
  const fmtDate = (d) => d.toLocaleDateString(lang === "en" ? "en-GB" : "ar-SA-u-ca-gregory-nu-latn", { day: "numeric", month: "long", year: "numeric" });
  const periodName = t(`ldPeriod_${period}`);
  const sectorName = sector === "all" ? t("ldAllSectors") : all.find((s) => s.key === sector)?.label;

  function exportPdf() {
    const old = document.title;
    const day = new Date().toISOString().slice(0, 10);
    document.title = `Basira - ${t("ldTitle")} - ${periodName} - ${day}`;
    const restore = () => { document.title = old; window.removeEventListener("afterprint", restore); };
    window.addEventListener("afterprint", restore);
    window.print();
  }

  const progress = body?.progress;
  return (
    <div className="leaders-page max-w-6xl mx-auto px-6 py-10 space-y-6 print:px-0 print:py-0 print:max-w-none">
      {/* Shown only in the PDF */}
      <div className="hidden print:block leaders-print-head">
        <div className="flex items-end justify-between border-b-2 border-basira-gold pb-2 mb-3">
          <div>
            <p className="text-xs font-bold text-basira-gold">{t("ldPrintBrand")}</p>
            <h1 className="text-2xl font-black">{t("ldTitle")}{sector !== "all" && sectorName ? ` - ${sectorName}` : ""}</h1>
          </div>
          <p className="text-xs text-end">{t("ldPrintMade")}: {fmtDate(new Date())}</p>
        </div>
        <p className="text-xs leading-5">
          <b>{t("ldPeriod")}:</b> {periodName}
          {priceDate && <> · <b>{t("ldPriceDate")}:</b> {fmtDate(new Date(priceDate))}</>}
          {" "}· <b>{t("ldSource")}:</b> Alpha Vantage ({t("ldAdjusted")})
        </p>
        <p className="text-xs leading-5 mt-1">{t("ldUniverse", { n: body?.universe || 0 })}</p>
      </div>

      <header className="print:hidden space-y-2">
        <h1 className="text-3xl font-black">{t("ldTitle")}</h1>
        <p className="text-basira-cream-dim leading-7 max-w-3xl">{t("ldIntro")}</p>
        <p className="text-xs text-basira-cream-dim">{t("ldUniverse", { n: body?.universe || 0 })}</p>
      </header>

      <div className="print:hidden flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2" role="tablist" aria-label={t("ldPeriod")}>
          {PERIODS.map((p) => (
            <button key={p} role="tab" aria-selected={period === p} onClick={() => choosePeriod(p)}
              className={`px-4 py-2 rounded-full text-sm font-bold border ${period === p
                ? "bg-basira-gold text-basira-ink border-basira-gold" : "border-basira-cream/20 hover:bg-basira-cream/10"}`}>
              {t(`ldPeriod_${p}`)}
            </button>
          ))}
        </div>
        <div className="flex gap-2">
          {isAdmin && body && body.status !== "needs_premium" && (
            <button onClick={() => load(true)} disabled={body.refreshing}
              className="px-3 h-10 rounded-xl border border-basira-cream/20 text-sm text-basira-cream-dim hover:bg-basira-cream/10 disabled:opacity-50">
              {t("ldRebuild")}
            </button>
          )}
          <button onClick={exportPdf} disabled={!shown.some((s) => s.items.length)}
            className="flex items-center gap-2 px-4 h-10 rounded-xl bg-basira-gold text-basira-ink font-black hover:brightness-110 disabled:opacity-40">
            <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 4v11m0 0-4-4m4 4 4-4M5 19h14" />
            </svg>
            {t("ldExport")}
          </button>
        </div>
      </div>

      {all.length > 0 && (
        <div className="print:hidden flex flex-wrap gap-2" role="tablist" aria-label={t("ldSectorFilter")}>
          {[{ key: "all", label: t("ldAllSectors") }, ...all].map((x) => (
            <button key={x.key} role="tab" aria-selected={sector === x.key} onClick={() => setSector(x.key)}
              className={`px-3 py-1.5 rounded-full text-xs font-bold border ${sector === x.key
                ? "bg-basira-cream text-basira-ink border-basira-cream" : "border-basira-cream/15 hover:bg-basira-cream/10"}`}>
              {x.label}
            </button>
          ))}
        </div>
      )}

      {state.loading && (
        <div className="rounded-[24px] basira-glass p-6 space-y-3" aria-live="polite">
          {[90, 70, 80].map((w) => <div key={w} className="h-3 rounded bg-basira-cream/10 animate-pulse" style={{ width: `${w}%` }} />)}
        </div>
      )}
      {state.error && <p className="text-sm text-red-300 print:hidden">{state.error}</p>}
      {body?.status === "needs_premium" && (
        <p className="rounded-2xl basira-glass p-5 text-sm leading-7 text-basira-cream-dim">{t("ldNeedsPremium")}</p>
      )}
      {body?.status === "error" && (
        <p className="rounded-2xl basira-glass p-5 text-sm text-red-300">{t("ldError")}</p>
      )}
      {progress && (
        <div className="print:hidden rounded-2xl basira-glass p-5 space-y-2" aria-live="polite">
          <p className="text-sm text-basira-gold">{body.status === "building" ? t("ldBuilding") : t("ldRefreshing")}</p>
          <div className="h-2 rounded-full bg-basira-cream/10 overflow-hidden">
            <div className="h-full bg-basira-gold transition-all" style={{ width: `${(progress.done / Math.max(1, progress.total)) * 100}%` }} />
          </div>
          <p className="text-xs text-basira-cream-dim tabular-nums">{t("ldProgress", { done: progress.done, total: progress.total })}</p>
        </div>
      )}

      {body?.status === "ready" && (
        <>
          <p className="print:hidden text-xs text-basira-cream-dim">
            {priceDate && <>{t("ldPriceDate")}: {fmtDate(new Date(priceDate))} · </>}
            {builtAt && <>{t("ldUpdated")}: {fmtDate(builtAt)} · </>}
            {t("ldSource")}: Alpha Vantage ({t("ldAdjusted")})
          </p>
          <div className={`grid gap-5 ${sector === "all" ? "lg:grid-cols-2 print:grid-cols-2" : ""} print:gap-3`}>
            {shown.map((s) => <SectorTable key={s.key} s={s} t={t} />)}
          </div>
        </>
      )}

      <p className="text-xs leading-6 rounded-lg border border-basira-gold/30 bg-basira-gold/10 px-3 py-2">{t("ldDisclaimer")}</p>
    </div>
  );
}
