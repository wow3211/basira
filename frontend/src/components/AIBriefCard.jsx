import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { getBrief } from "../api/assets";
import { useAuth } from "../context/AuthContext";
import { useLang } from "../i18n/LanguageContext";

function SourceChips({ ids, sources, numbering }) {
  const { t } = useLang();
  return (
    <span className="inline-flex flex-wrap gap-1 ms-1.5 align-middle">
      {ids.map((id) => {
        const src = sources?.[id];
        if (id.startsWith("N") && src?.url) {
          return (
            <a
              key={id}
              href={src.url}
              target="_blank"
              rel="noopener noreferrer"
              title={`${src.headline} — ${src.source}, ${src.date}`}
              className="text-[11px] px-1.5 py-0.5 rounded-md bg-basira-gold/15 text-basira-gold font-bold hover:bg-basira-gold/25"
            >
              {numbering[id]}
            </a>
          );
        }
        const label = { F: t("aiSrcF"), V: t("aiSrcV"), P: t("aiSrcP") }[id] || id;
        return (
          <span key={id} className="text-[11px] px-1.5 py-0.5 rounded-md bg-basira-cream/10 text-basira-cream-dim">
            {label}
          </span>
        );
      })}
    </span>
  );
}

function Section({ title, points, sources, numbering, tone }) {
  const { t } = useLang();
  return (
    <div className="rounded-xl bg-basira-navy p-4">
      <p className={`text-sm font-bold mb-2 ${tone}`}>{title}</p>
      {points.length === 0 ? (
        <p className="text-xs text-basira-cream-dim/70">{t("aiNone")}</p>
      ) : (
        <ul className="space-y-2">
          {points.map((p, i) => (
            <li key={i} className="text-sm text-basira-cream/90 leading-7">
              {p.text}
              <SourceChips ids={p.sources} sources={sources} numbering={numbering} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// Claude reads the stored data for this stock and writes a short, cited brief.
export default function AIBriefCard({ ticker, available }) {
  const { t, lang } = useLang();
  const { isAdmin } = useAuth();
  const [state, setState] = useState({ loading: false, data: null, error: "" });
  const inflight = useRef("");

  function load(force = false) {
    const key = `${ticker}|${lang}|${force}`;
    if (inflight.current === key) return; // StrictMode / double clicks: one paid call only
    inflight.current = key;
    setState((s) => ({ ...s, loading: true, error: "" }));
    getBrief(ticker, lang, force)
      .then((data) => setState({ loading: false, data, error: data.error || "" }))
      .catch(() => setState((s) => ({ ...s, loading: false, error: t("aiError") })))
      .finally(() => {
        inflight.current = "";
      });
  }

  useEffect(() => {
    if (available) load(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ticker, lang, available]);

  if (!available) {
    return (
      <div className="rounded-2xl border border-dashed border-basira-cream/15 p-6 text-sm text-basira-cream-dim leading-7">
        <p className="font-bold text-basira-cream mb-1">✦ {t("aiTitle")}</p>
        {t("aiOff")}{" "}
        {isAdmin && (
          <Link to="/admin" className="text-basira-gold font-bold hover:underline">
            {t("aiOffAdmin")}
          </Link>
        )}
      </div>
    );
  }

  const brief = state.data?.brief;
  const sources = brief?.sources || {};
  // News sources are numbered 1..n in the order they were given to the AI.
  const numbering = Object.fromEntries(
    Object.keys(sources)
      .filter((k) => k.startsWith("N"))
      .map((k) => [k, k.slice(1)])
  );
  const newsCount = Object.keys(numbering).length;

  return (
    <div className="rounded-2xl border border-basira-gold/25 bg-basira-navy-light p-6 sm:p-8 space-y-5">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h2 className="text-lg font-bold">
            <span className="text-basira-gold">✦</span> {t("aiTitle")}
          </h2>
          <p className="text-xs text-basira-cream-dim mt-1">{t("aiSub", { n: newsCount })}</p>
        </div>
        {brief && !state.loading && (
          <button onClick={() => load(true)} className="text-xs px-3 py-2 rounded-lg border border-basira-cream/20 text-basira-cream-dim hover:bg-basira-cream/10">
            {t("aiRegenerate")}
          </button>
        )}
      </div>

      {state.loading && (
        <div className="space-y-3" aria-live="polite">
          <p className="text-sm text-basira-gold">{t("aiLoading")}</p>
          {[80, 95, 70].map((w) => (
            <div key={w} className="h-3 rounded bg-basira-cream/10 animate-pulse" style={{ width: `${w}%` }} />
          ))}
        </div>
      )}

      {state.error && !state.loading && <p className="text-sm text-red-300">{state.error}</p>}

      {brief && !state.loading && (
        <>
          {brief.summary && <p className="leading-8 text-basira-cream/95">{brief.summary}</p>}
          <div className="grid md:grid-cols-2 gap-3">
            <Section title={t("aiDrivers")} points={brief.value_drivers} sources={sources} numbering={numbering} tone="text-basira-gold" />
            <Section title={t("aiPlans")} points={brief.future_plans} sources={sources} numbering={numbering} tone="text-green-300" />
            <Section title={t("aiChallenges")} points={brief.challenges} sources={sources} numbering={numbering} tone="text-red-300" />
            {brief.valuation_view && (
              <div className="rounded-xl bg-basira-navy p-4">
                <p className="text-sm font-bold mb-2">{t("aiValuation")}</p>
                <p className="text-sm text-basira-cream/90 leading-7">
                  {brief.valuation_view}
                  <SourceChips ids={["V"]} sources={sources} numbering={numbering} />
                </p>
              </div>
            )}
          </div>
          <p className="text-[11px] text-basira-cream-dim/70 leading-5">{t("aiDisclaimer")}</p>
        </>
      )}
    </div>
  );
}
