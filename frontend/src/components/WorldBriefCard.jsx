import { useEffect, useRef, useState } from "react";
import { getMarketBrief } from "../api/market";
import { useLang } from "../i18n/LanguageContext";
import { Takeaway, ThreadSection } from "./Thread";

// "What is happening in the world?" - world/economy news explained by the AI:
// the events, what they can mean for markets and sectors, what to watch next.
// Without an AI key it still lists the latest headlines.
export default function WorldBriefCard() {
  const { t, lang } = useLang();
  const [state, setState] = useState({ loading: true, data: null, error: "" });
  const inflight = useRef("");

  function load(force = false) {
    const key = `${lang}|${force}`;
    if (inflight.current === key) return;
    inflight.current = key;
    setState((s) => ({ ...s, loading: true, error: "" }));
    getMarketBrief(lang, force)
      .then((data) => setState({ loading: false, data, error: data.error || "" }))
      .catch((err) => setState((s) => ({ loading: false, data: s.data, error: err.response?.status === 429 ? t("errLimit") : t("aiError") })))
      .finally(() => { inflight.current = ""; });
  }

  useEffect(() => {
    load(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang]);

  const brief = state.data?.brief;
  const sources = brief?.sources || {};
  const headlines = state.data?.headlines || [];

  return (
    <article className="rounded-[24px] basira-glass shadow-basira p-6 sm:p-7 space-y-5">
      <header className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[.18em] text-sky-300 font-bold">🌐 {t("worldTag")}</p>
          <h2 className="text-xl font-black mt-1">{t("worldTitle")}</h2>
        </div>
        {brief && !state.loading && (
          <button onClick={() => load(true)} title={t("aiRegenerate")} aria-label={t("aiRegenerate")}
            className="w-8 h-8 rounded-lg border border-basira-cream/20 text-basira-cream-dim hover:bg-basira-cream/10 grid place-items-center shrink-0">
            <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v4h-4" /></svg>
          </button>
        )}
      </header>

      {state.loading && (
        <div className="space-y-3" aria-live="polite">
          <p className="text-sm text-sky-300">{t("worldLoading")}</p>
          {[90, 75, 85].map((w) => <div key={w} className="h-3 rounded bg-basira-cream/10 animate-pulse" style={{ width: `${w}%` }} />)}
        </div>
      )}
      {state.error && !state.loading && <p className="text-sm text-red-300">{state.error}</p>}

      {brief && !state.loading && (
        <div className="space-y-5">
          {brief.hook && <p className="text-xl font-black leading-snug text-basira-gold">{brief.hook}</p>}
          <ThreadSection title={t("worldEvents")} points={brief.events} sources={sources} accent="bg-sky-400" />
          <ThreadSection title={t("worldImpact")} points={brief.impact} sources={sources} accent="bg-basira-gold" />
          <ThreadSection title={t("worldWatch")} points={brief.watch} sources={sources} accent="bg-basira-cream" />
          <Takeaway label={t("thTakeaway")} text={brief.takeaway} />
          <p className="text-[11px] text-basira-cream-dim/70">{t("aiDisclaimerShort")}</p>
        </div>
      )}

      {!state.loading && !brief && headlines.length > 0 && (
        <ul className="space-y-2">
          {headlines.map((h) => (
            <li key={h.url} className="text-sm leading-6">
              <a href={h.url} target="_blank" rel="noopener noreferrer" className="hover:text-basira-gold" dir="auto">{h.headline}</a>
              <span className="text-xs text-basira-cream-dim"> · {h.source}</span>
            </li>
          ))}
        </ul>
      )}
      {!state.loading && !brief && headlines.length === 0 && !state.error && (
        <p className="text-sm text-basira-cream-dim">{t("worldEmpty")}</p>
      )}
    </article>
  );
}
