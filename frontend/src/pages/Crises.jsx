import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { getCrisisRadar } from "../api/market";
import { useLang } from "../i18n/LanguageContext";
import { Sources } from "../components/Thread";

const pct = (v) => (v === null || v === undefined ? "-" : `${v > 0 ? "+" : ""}${v.toFixed(0)}%`);
const tone = (v) => (v === null || v === undefined ? "" : v < 0 ? "text-red-300" : v > 0 ? "text-emerald-300" : "");

function History({ c, t }) {
  if (!c.loaded) {
    return <p className="text-[11px] text-basira-cream-dim mt-1">{t("crOpenToLoad")}</p>;
  }
  const h = c.history;
  if (!h) return <p className="text-[11px] text-basira-cream-dim mt-1">{t("crNoHistory")}</p>;
  const back = h.weeks_to_recover === 0
    ? t("crNoDrop")
    : h.weeks_to_recover === null ? t("crNotRecovered") : t("crRecoverWeeks", { n: h.weeks_to_recover });
  return (
    <dl className="grid grid-cols-2 sm:grid-cols-4 gap-x-3 gap-y-1 mt-2 text-[11px]">
      <div><dt className="text-basira-cream-dim">{t("crAfter1m")}</dt><dd className={`font-bold ${tone(h.change_1m)}`} dir="ltr">{pct(h.change_1m)}</dd></div>
      <div>
        <dt className="text-basira-cream-dim">{h.max_drop < 0 ? t("crDrop") : t("crRise")}</dt>
        <dd className={`font-bold ${h.max_drop < 0 ? "text-red-300" : "text-emerald-300"}`} dir="ltr">{pct(h.max_drop < 0 ? h.max_drop : h.max_rise_6m)}</dd>
      </div>
      <div><dt className="text-basira-cream-dim">{t("crRecover")}</dt><dd className="font-bold">{back}</dd></div>
      <div><dt className="text-basira-cream-dim">{t("crAfter1y")}</dt><dd className={`font-bold ${tone(h.change_1y)}`} dir="ltr">{pct(h.change_1y)}</dd></div>
    </dl>
  );
}

function Side({ title, items, color, t }) {
  if (!items?.length) return null;
  return (
    <div className="space-y-2">
      <h4 className={`text-sm font-black ${color}`}>{title}</h4>
      <ul className="space-y-2">
        {items.map((c) => (
          <li key={c.ticker} className="rounded-xl bg-basira-cream/5 border border-basira-cream/10 px-3 py-2.5">
            <Link to={`/dashboard?ticker=${encodeURIComponent(c.ticker)}`} className="font-bold hover:text-basira-gold" dir="ltr">
              {c.ticker} <span className="font-normal text-basira-cream-dim text-xs">· {c.name}</span>
            </Link>
            <p className="text-sm leading-6 text-basira-cream/90 mt-0.5">{c.why}</p>
            <History c={c} t={t} />
          </li>
        ))}
      </ul>
    </div>
  );
}

// Crisis radar: the current crises found in world news, the known stocks each
// one can pressure or help (with the chain of effect), what will decide it,
// and how those stocks moved in the most similar past crisis.
export default function Crises() {
  const { t, lang } = useLang();
  const [state, setState] = useState({ loading: true, body: null, error: "" });
  const inflight = useRef("");

  function load(force = false) {
    const key = `${lang}|${force}`;
    if (inflight.current === key) return;
    inflight.current = key;
    setState((s) => ({ ...s, loading: true, error: "" }));
    getCrisisRadar(lang, force)
      .then((body) => setState({ loading: false, body, error: body.error || "" }))
      .catch((err) => setState((s) => ({ loading: false, body: s.body, error: err.response?.status === 429 ? t("errLimit") : t("aiError") })))
      .finally(() => { inflight.current = ""; });
  }

  useEffect(() => {
    load(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang]);

  const radar = state.body?.radar;
  const sources = radar?.sources || {};
  const sectorChips = state.body?.sectors || [];
  const [sector, setSector] = useState(() => {
    try { return localStorage.getItem("basira_crisis_sector") || "all"; } catch { return "all"; }
  });
  function chooseSector(key) {
    setSector(key);
    try { localStorage.setItem("basira_crisis_sector", key); } catch { /* ignore */ }
  }
  // Only the crises that reach the chosen sector, and in each one the companies of that sector
  // (all companies if the crisis touches the sector without naming one of its companies).
  const events = (radar?.events || [])
    .filter((ev) => sector === "all" || (ev.sectors || []).includes(sector))
    .map((ev) => {
      if (sector === "all") return ev;
      const only = (list) => (list || []).filter((c) => c.sector === sector);
      const hurt = only(ev.hurt), benefit = only(ev.benefit);
      return hurt.length || benefit.length ? { ...ev, hurt, benefit } : ev;
    });
  const sectorName = sectorChips.find((x) => x.key === sector)?.label;

  return (
    <div className="max-w-5xl mx-auto px-6 py-10 space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black">{t("crTitle")}</h1>
          <p className="text-basira-cream-dim leading-7 mt-2 max-w-3xl">{t("crIntro")}</p>
          <p className="text-sm rounded-lg border border-basira-gold/30 bg-basira-gold/10 px-3 py-2 mt-3 inline-block">{t("crDisclaimer")}</p>
        </div>
        {radar && !state.loading && (
          <button onClick={() => load(true)} title={t("aiRegenerate")} aria-label={t("aiRegenerate")}
            className="w-9 h-9 rounded-lg border border-basira-cream/20 text-basira-cream-dim hover:bg-basira-cream/10 grid place-items-center shrink-0">
            <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v4h-4" /></svg>
          </button>
        )}
      </header>

      {state.loading && (
        <div className="rounded-[24px] basira-glass p-6 space-y-3" aria-live="polite">
          <p className="text-sm text-basira-gold">{t("crLoading")}</p>
          {[90, 70, 80].map((w) => <div key={w} className="h-3 rounded bg-basira-cream/10 animate-pulse" style={{ width: `${w}%` }} />)}
        </div>
      )}
      {state.error && !state.loading && <p className="text-sm text-red-300">{state.error}</p>}
      {!state.loading && state.body?.available === false && <p className="text-sm text-basira-cream-dim">{t("crNoAi")}</p>}
      {!state.loading && radar && sectorChips.length > 0 && (
        <div className="flex flex-wrap gap-2" role="tablist" aria-label={t("crFilter")}>
          {[{ key: "all", label: t("crAll"), count: radar.events.length }, ...sectorChips].map((x) => (
            <button key={x.key} role="tab" aria-selected={sector === x.key} onClick={() => chooseSector(x.key)}
              className={`px-3 py-1.5 rounded-full text-sm font-bold border ${sector === x.key
                ? "bg-basira-gold text-basira-ink border-basira-gold"
                : x.count ? "border-basira-cream/20 hover:bg-basira-cream/10" : "border-basira-cream/10 text-basira-cream-dim/70 hover:bg-basira-cream/5"}`}>
              {x.label} <span className="tabular-nums text-xs opacity-80">{x.count}</span>
            </button>
          ))}
        </div>
      )}
      {!state.loading && radar && radar.events.length === 0 && <p className="text-sm text-basira-cream-dim">{t("crNone")}</p>}
      {!state.loading && radar && radar.events.length > 0 && events.length === 0 && (
        <p className="rounded-2xl basira-glass p-5 text-sm text-basira-cream-dim">{t("crSectorEmpty", { sector: sectorName || "" })}</p>
      )}

      {!state.loading && events.map((ev, i) => (
        <article key={i} className="rounded-[24px] basira-glass shadow-basira p-6 sm:p-7 space-y-5">
          <header className="space-y-2">
            <div className="flex flex-wrap gap-2 text-[11px] font-bold">
              <span className="px-2 py-0.5 rounded-full bg-red-400/15 text-red-300">{t(`crKind_${ev.kind}`)}</span>
              <span className="px-2 py-0.5 rounded-full bg-basira-cream/10 text-basira-cream-dim">{t(`crScope_${ev.scope}`)}</span>
            </div>
            <h2 className="text-xl font-black">{ev.title}</h2>
            <p className="text-sm leading-7 text-basira-cream/90">{ev.summary}<Sources ids={ev.sources} sources={sources} /></p>
          </header>

          <div className="grid md:grid-cols-2 gap-5">
            <Side title={t("crHurt")} items={ev.hurt} color="text-red-300" t={t} />
            <Side title={t("crBenefit")} items={ev.benefit} color="text-emerald-300" t={t} />
          </div>

          {ev.similar_past_label && (
            <p className="text-xs text-basira-cream-dim">
              {t("crSimilar")}: <b className="text-basira-cream">{ev.similar_past_label}</b>. {t("crHistoryTitle", { crisis: ev.similar_past_label })}
            </p>
          )}

          {ev.decision_points?.length > 0 && (
            <section className="rounded-xl bg-basira-gold/10 border border-basira-gold/30 px-4 py-3 space-y-1">
              <h4 className="text-sm font-black text-basira-gold">{t("crDecide")}</h4>
              <ul className="space-y-1">
                {ev.decision_points.map((d, k) => (
                  <li key={k} className="text-sm leading-7">- {d.text}<Sources ids={d.sources} sources={sources} /></li>
                ))}
              </ul>
            </section>
          )}
        </article>
      ))}

      <p className="text-xs text-basira-cream-dim/80">{t("crDisclaimer")}</p>
    </div>
  );
}
